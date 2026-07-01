#include <TFile.h>
#include <TROOT.h>
#include <TSystem.h>
#include <TTree.h>

#include <algorithm>
#include <cctype>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace {

struct Row {
  std::string sourceId;
  int crabJobId = -1;
  long long treeEntries = 0;
  std::string storePath;
  std::string outputUrl;
};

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

long long toLongLong(const std::string& text, long long fallback = 0) {
  try {
    return std::stoll(trim(text));
  } catch (...) {
    return fallback;
  }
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
  const char* env = gSystem->Getenv("HF_GAP_SIDECAR_COPY_DAVS_HOSTS");
  std::vector<std::string> hosts;
  if (!env || !*env) {
    hosts.push_back("t2dsk0012.cmsaf.mit.edu");
    hosts.push_back("t2dsk0013.cmsaf.mit.edu");
    hosts.push_back("t2dsk0014.cmsaf.mit.edu");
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

bool copySidecar(const std::string& storePath, std::string& tempPath, std::string& error) {
  const auto hosts = davsCopyHosts();
  for (const auto& host : hosts) {
    tempPath = "/tmp/hf_gap_sidecar_probe_" + std::to_string(static_cast<long long>(gSystem->GetPid())) + ".root";
    const std::string davsUrl = "davs://" + host + ":8443" + storePath;
    const std::string command =
        "GFAL_PYTHONBIN=/usr/bin/python3 "
        "PYTHONPATH=/usr/lib64/python3.9/lib-dynload:/usr/lib64/python3.9/site-packages:"
        "/usr/lib/python3.9/site-packages "
        "/usr/bin/gfal-copy -f " +
        shellQuote(davsUrl) + " " + shellQuote("file://" + tempPath) + " >/dev/null 2>&1";
    const int status = gSystem->Exec(command.c_str());
    if (status == 0) {
      return true;
    }
    error = "copy failed from " + host + " status " + std::to_string(status);
    gSystem->Unlink(tempPath.c_str());
    tempPath.clear();
  }
  return false;
}

std::vector<Row> readRows(const char* manifestCsv, const std::string& sourceId) {
  std::ifstream in(manifestCsv);
  std::vector<Row> rows;
  std::string line;
  std::getline(in, line);
  while (std::getline(in, line)) {
    if (line.empty()) {
      continue;
    }
    auto fields = split(line, ',');
    if (fields.size() < 19) {
      continue;
    }
    Row row;
    row.sourceId = trim(fields[0]);
    row.crabJobId = static_cast<int>(toLongLong(fields[4], -1));
    row.treeEntries = toLongLong(fields[12], 0);
    row.storePath = trim(fields[17]);
    row.outputUrl = trim(fields[18]);
    if (row.sourceId == sourceId) {
      rows.push_back(row);
    }
  }
  std::sort(rows.begin(), rows.end(), [](const Row& a, const Row& b) {
    return a.crabJobId < b.crabJobId;
  });
  return rows;
}

}  // namespace

void probe_hf_sidecar_event_key(
    const char* manifestCsv,
    const char* sourceId,
    unsigned int targetRun,
    unsigned int targetLumi,
    unsigned long long targetEvt) {
  gROOT->SetBatch(kTRUE);
  const auto rows = readRows(manifestCsv, sourceId);
  std::cout << "rows " << rows.size() << std::endl;
  long long cumulative = 0;
  for (const auto& row : rows) {
    std::string tempPath;
    std::string error;
    if (!copySidecar(row.storePath, tempPath, error)) {
      std::cout << "copy_failed job=" << row.crabJobId << " " << error << std::endl;
      cumulative += row.treeEntries;
      continue;
    }
    TFile* file = TFile::Open(tempPath.c_str(), "READ");
    TTree* tree = file ? dynamic_cast<TTree*>(file->Get("hfGapSidecar/hfGapSidecar")) : nullptr;
    unsigned int run = 0;
    unsigned int lumi = 0;
    unsigned long long evt = 0;
    bool gapgammaN = false;
    bool gapNgamma = false;
    float hfEMaxPlus = 0;
    float hfEMaxMinus = 0;
    if (tree) {
      tree->SetBranchAddress("run", &run);
      tree->SetBranchAddress("lumi", &lumi);
      tree->SetBranchAddress("evt", &evt);
      tree->SetBranchAddress("gapgammaN", &gapgammaN);
      tree->SetBranchAddress("gapNgamma", &gapNgamma);
      tree->SetBranchAddress("HFEMaxPlus", &hfEMaxPlus);
      tree->SetBranchAddress("HFEMaxMinus", &hfEMaxMinus);
      const long long entries = tree->GetEntries();
      for (long long entry = 0; entry < entries; ++entry) {
        tree->GetEntry(entry);
        if (run == targetRun && lumi == targetLumi && evt == targetEvt) {
          std::cout << "FOUND"
                    << " source=" << sourceId
                    << " crab_job_id=" << row.crabJobId
                    << " sidecar_entry=" << entry
                    << " cumulative_entry=" << (cumulative + entry)
                    << " gapgammaN=" << gapgammaN
                    << " gapNgamma=" << gapNgamma
                    << " HFEMaxPlus=" << hfEMaxPlus
                    << " HFEMaxMinus=" << hfEMaxMinus
                    << std::endl;
          file->Close();
          delete file;
          gSystem->Unlink(tempPath.c_str());
          return;
        }
      }
    }
    if (file) {
      file->Close();
      delete file;
    }
    gSystem->Unlink(tempPath.c_str());
    cumulative += row.treeEntries;
    if (row.crabJobId % 25 == 0) {
      std::cout << "scanned job=" << row.crabJobId << " cumulative=" << cumulative << std::endl;
    }
  }
  std::cout << "NOT_FOUND cumulative=" << cumulative << std::endl;
}
