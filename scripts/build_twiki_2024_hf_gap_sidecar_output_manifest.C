#include <TBranch.h>
#include <TFile.h>
#include <TKey.h>
#include <TROOT.h>
#include <TSystem.h>
#include <TTree.h>

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

namespace {

std::vector<std::string> split(const std::string& text, char delimiter) {
  std::vector<std::string> parts;
  std::stringstream stream(text);
  std::string part;
  while (std::getline(stream, part, delimiter)) {
    parts.push_back(part);
  }
  return parts;
}

std::string trim(std::string text) {
  while (!text.empty() && std::isspace(static_cast<unsigned char>(text.front()))) {
    text.erase(text.begin());
  }
  while (!text.empty() && std::isspace(static_cast<unsigned char>(text.back()))) {
    text.pop_back();
  }
  return text;
}

std::string sanitize(std::string text) {
  std::replace(text.begin(), text.end(), ',', ';');
  std::replace(text.begin(), text.end(), '\n', ' ');
  std::replace(text.begin(), text.end(), '\r', ' ');
  return text;
}

std::string jsonEscape(const std::string& text) {
  std::string out;
  for (const char c : text) {
    if (c == '"' || c == '\\') {
      out.push_back('\\');
    }
    out.push_back(c);
  }
  return out;
}

std::string storePath(const std::string& url) {
  const std::string marker = "//store/";
  const auto pos = url.find(marker);
  if (pos == std::string::npos) {
    return "";
  }
  return "/store/" + url.substr(pos + marker.size());
}

std::string basename(const std::string& path) {
  const auto pos = path.find_last_of('/');
  return pos == std::string::npos ? path : path.substr(pos + 1);
}

std::string jobIdFromName(const std::string& name) {
  const std::string prefix = "hf_gap_sidecar_";
  const std::string suffix = ".root";
  if (name.rfind(prefix, 0) != 0 || name.size() <= prefix.size() + suffix.size() ||
      name.compare(name.size() - suffix.size(), suffix.size(), suffix) != 0) {
    return "";
  }
  return name.substr(prefix.size(), name.size() - prefix.size() - suffix.size());
}

bool hasBranch(TTree* tree, const std::string& branchName) {
  return tree && tree->GetBranch(branchName.c_str());
}

std::string shellQuote(const std::string& text) {
  std::string quoted = "'";
  for (const char c : text) {
    if (c == '\'') {
      quoted += "'\\''";
    } else {
      quoted.push_back(c);
    }
  }
  quoted += "'";
  return quoted;
}

std::vector<std::string> davsCopyHosts() {
  std::vector<std::string> hosts;
  const char* env = gSystem->Getenv("HF_GAP_SIDECAR_COPY_DAVS_HOSTS");
  if (!env || !*env) {
    return hosts;
  }
  for (const auto& rawHost : split(env, ',')) {
    std::string host = trim(rawHost);
    if (!host.empty()) {
      hosts.push_back(host);
    }
  }
  return hosts;
}

}  // namespace

void build_twiki_2024_hf_gap_sidecar_output_manifest(
    const char* inputCsv = "/afs/cern.ch/user/t/tewaldjr/crab_status_area/twiki_2024_hf_gap_sidecar_output_urls.csv",
    const char* outDir = "/afs/cern.ch/user/t/tewaldjr/crab_status_area/hf_gap_sidecar_manifest_20260622") {
  gROOT->SetBatch(kTRUE);
  gSystem->mkdir(outDir, kTRUE);

  const std::vector<std::string> expectedBranches = {
      "run", "lumi", "evt", "event", "nPackedPFCandidates", "nHFPFPlus",
      "nHFPFMinus", "HFEMaxPlus", "HFEMaxMinus", "hiHFPlus_pf",
      "hiHFMinus_pf", "gapgammaN", "gapNgamma", "hfPlusGapThresholdGeV",
      "hfMinusGapThresholdGeV", "etaMinAbs", "etaMaxAbs"};

  const std::string outputCsv =
      std::string(outDir) + "/twiki_2024_hf_gap_sidecar_file_manifest.csv";
  const std::string summaryJson =
      std::string(outDir) + "/twiki_2024_hf_gap_sidecar_file_manifest_summary.json";

  std::ifstream in(inputCsv);
  if (!in) {
    std::cerr << "Failed to open input CSV: " << inputCsv << std::endl;
    gSystem->Exit(2);
  }
  std::ofstream out(outputCsv);
  if (!out) {
    std::cerr << "Failed to open output CSV: " << outputCsv << std::endl;
    gSystem->Exit(3);
  }

  out << "source_id,promptness,photon_beam,output_index,crab_job_id,dataset_dir,"
         "crab_request_dir,crab_timestamp,crab_subdir,output_file_name,file_size_bytes,"
         "tree_path,tree_entries,branch_count,missing_branches,validation_status,"
         "validation_error,store_path,output_url\n";
  out.flush();

  std::map<std::string, long long> rowCounts;
  std::map<std::string, long long> entryCounts;
  std::map<std::string, long long> sizeCounts;
  std::map<std::string, long long> validationCounts;
  long long totalRows = 0;
  long long totalEntries = 0;
  long long totalSize = 0;
  const std::vector<std::string> copyHosts = davsCopyHosts();

  std::string line;
  std::getline(in, line);
  while (std::getline(in, line)) {
    if (line.empty()) {
      continue;
    }
    const auto fields = split(line, ',');
    if (fields.size() < 5) {
      continue;
    }
    const std::string sourceId = trim(fields[0]);
    const std::string promptness = trim(fields[1]);
    const std::string photonBeam = trim(fields[2]);
    const std::string outputIndex = trim(fields[3]);
    const std::string url = trim(fields[4]);
    const std::string store = storePath(url);
    const auto pathParts = split(store, '/');

    const std::string datasetDir = pathParts.size() > 6 ? pathParts[6] : "";
    const std::string crabRequestDir = pathParts.size() > 7 ? pathParts[7] : "";
    const std::string crabTimestamp = pathParts.size() > 8 ? pathParts[8] : "";
    const std::string crabSubdir = pathParts.size() > 9 ? pathParts[9] : "";
    const std::string fileName = basename(store);
    const std::string crabJobId = jobIdFromName(fileName);

    long long fileSize = -1;
    long long treeEntries = -1;
    int branchCount = -1;
    std::string treePath;
    std::string missingBranches;
    std::string validationStatus = "not_validated";
    std::string validationError;
    std::string openUrl = url;
    std::string tempPath;

    if (!copyHosts.empty()) {
      validationStatus = "copy_failed";
      for (const auto& copyHost : copyHosts) {
        const std::string davsUrl = "davs://" + copyHost + ":8443" + store;
        tempPath = "/tmp/hf_gap_sidecar_validate_" +
                   std::to_string(static_cast<long long>(gSystem->GetPid())) + "_" +
                   std::to_string(totalRows) + ".root";
        const std::string copyCommand =
            "GFAL_PYTHONBIN=/usr/bin/python3 "
            "PYTHONPATH=/usr/lib64/python3.9/lib-dynload:/usr/lib64/python3.9/site-packages:"
            "/usr/lib/python3.9/site-packages "
            "/usr/bin/gfal-copy -f " + shellQuote(davsUrl) + " " +
            shellQuote("file://" + tempPath) + " >/dev/null 2>&1";
        const int copyStatus = gSystem->Exec(copyCommand.c_str());
        if (copyStatus == 0) {
          openUrl = tempPath;
          validationStatus = "not_validated";
          validationError.clear();
          break;
        }
        validationError = "gfal-copy failed from " + copyHost + " with status " +
                          std::to_string(copyStatus);
        gSystem->Unlink(tempPath.c_str());
        tempPath.clear();
      }
    }

    TFile* file = nullptr;
    if (validationStatus != "copy_failed") {
      file = TFile::Open(openUrl.c_str(), "READ");
    }
    if (validationStatus == "copy_failed") {
      // Keep the copy failure recorded above.
    } else if (!file || file->IsZombie()) {
      validationStatus = "open_failed";
      validationError = "TFile.Open returned null or zombie";
    } else {
      fileSize = static_cast<long long>(file->GetSize());
      TTree* tree = dynamic_cast<TTree*>(file->Get("hfGapSidecar/hfGapSidecar"));
      treePath = "hfGapSidecar/hfGapSidecar";
      if (!tree) {
        tree = dynamic_cast<TTree*>(file->Get("hfGapSidecar"));
        treePath = "hfGapSidecar";
      }
      if (!tree) {
        validationStatus = "tree_missing";
        validationError = "Missing hfGapSidecar/hfGapSidecar tree";
      } else {
        treeEntries = static_cast<long long>(tree->GetEntries());
        branchCount = tree->GetListOfBranches() ? tree->GetListOfBranches()->GetEntries() : -1;
        std::vector<std::string> missing;
        for (const auto& branch : expectedBranches) {
          if (!hasBranch(tree, branch)) {
            missing.push_back(branch);
          }
        }
        for (size_t i = 0; i < missing.size(); ++i) {
          if (i) {
            missingBranches += ";";
          }
          missingBranches += missing[i];
        }
        validationStatus = missing.empty() ? "validated" : "missing_branches";
      }
      file->Close();
      delete file;
    }
    if (!tempPath.empty()) {
      gSystem->Unlink(tempPath.c_str());
    }

    out << sourceId << ',' << promptness << ',' << photonBeam << ',' << outputIndex << ','
        << crabJobId << ',' << datasetDir << ',' << crabRequestDir << ',' << crabTimestamp
        << ',' << crabSubdir << ',' << fileName << ',' << fileSize << ',' << treePath << ','
        << treeEntries << ',' << branchCount << ',' << missingBranches << ','
        << validationStatus << ',' << sanitize(validationError) << ',' << store << ',' << url
        << '\n';

    rowCounts[sourceId] += 1;
    validationCounts[validationStatus] += 1;
    if (treeEntries >= 0) {
      entryCounts[sourceId] += treeEntries;
      totalEntries += treeEntries;
    }
    if (fileSize >= 0) {
      sizeCounts[sourceId] += fileSize;
      totalSize += fileSize;
    }
    ++totalRows;
    if (totalRows % 10 == 0) {
      out.flush();
      std::cout << "validated " << totalRows << std::endl;
    }
  }
  out.close();

  std::ofstream summary(summaryJson);
  summary << "{\n";
  summary << "  \"input_csv\": \"" << jsonEscape(inputCsv) << "\",\n";
  summary << "  \"output_csv\": \"" << jsonEscape(outputCsv) << "\",\n";
  summary << "  \"rows\": " << totalRows << ",\n";
  summary << "  \"validated\": true,\n";
  summary << "  \"tree_entries_total\": " << totalEntries << ",\n";
  summary << "  \"file_size_bytes_total\": " << totalSize << ",\n";
  summary << "  \"row_counts_by_source\": {";
  bool first = true;
  for (const auto& item : rowCounts) {
    summary << (first ? "" : ", ") << "\"" << jsonEscape(item.first) << "\": " << item.second;
    first = false;
  }
  summary << "},\n";
  summary << "  \"tree_entries_by_source\": {";
  first = true;
  for (const auto& item : entryCounts) {
    summary << (first ? "" : ", ") << "\"" << jsonEscape(item.first) << "\": " << item.second;
    first = false;
  }
  summary << "},\n";
  summary << "  \"file_size_bytes_by_source\": {";
  first = true;
  for (const auto& item : sizeCounts) {
    summary << (first ? "" : ", ") << "\"" << jsonEscape(item.first) << "\": " << item.second;
    first = false;
  }
  summary << "},\n";
  summary << "  \"validation_status_counts\": {";
  first = true;
  for (const auto& item : validationCounts) {
    summary << (first ? "" : ", ") << "\"" << jsonEscape(item.first) << "\": " << item.second;
    first = false;
  }
  summary << "},\n";
  summary << "  \"status\": \""
          << (validationCounts.size() == 1 && validationCounts["validated"] == totalRows
                  ? "manifest_validated_all_rows"
                  : "manifest_built_with_validation_issues")
          << "\"\n";
  summary << "}\n";
  summary.close();

  std::cout << "Wrote " << outputCsv << std::endl;
  std::cout << "Wrote " << summaryJson << std::endl;
}
