#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "CommonTools/UtilAlgos/interface/TFileService.h"
#include "DataFormats/Common/interface/Handle.h"
#include "DataFormats/Common/interface/TriggerResults.h"
#include "DataFormats/PatCandidates/interface/PackedCandidate.h"
#include "FWCore/Common/interface/TriggerNames.h"
#include "FWCore/Framework/interface/Event.h"
#include "FWCore/Framework/interface/Frameworkfwd.h"
#include "FWCore/Framework/interface/MakerMacros.h"
#include "FWCore/Framework/interface/one/EDAnalyzer.h"
#include "FWCore/ParameterSet/interface/ParameterSet.h"
#include "FWCore/ServiceRegistry/interface/Service.h"
#include "TTree.h"

namespace {
std::string lowerCopy(std::string value) {
  std::transform(value.begin(), value.end(), value.begin(), [](unsigned char c) { return std::tolower(c); });
  return value;
}

bool contains(const std::string& lowerName, const std::string& needle) {
  return lowerName.find(needle) != std::string::npos;
}

int binIndex(const double value, const std::vector<double>& edges) {
  if (!std::isfinite(value)) {
    return -1;
  }
  for (std::size_t index = 0; index + 1 < edges.size(); ++index) {
    if (value >= edges[index] && value < edges[index + 1]) {
      return static_cast<int>(index);
    }
  }
  if (!edges.empty() && value >= edges.back()) {
    return static_cast<int>(edges.size() - 1);
  }
  return -1;
}

struct TriggerFlags {
  bool any = false;
  bool zeroBias = false;
  bool zdc = false;
  bool jet = false;
  bool upc = false;
  bool lowPt = false;
  bool highPt = false;
  bool zdc1nOr = false;
  bool zdc1nXor = false;
  bool zdc1nAsymXor = false;
};

struct CountSet {
  std::uint64_t events = 0;
  std::uint64_t hltValid = 0;
  std::uint64_t anyHlt = 0;
  std::uint64_t zeroBias = 0;
  std::uint64_t zdc = 0;
  std::uint64_t jet = 0;
  std::uint64_t upc = 0;
  std::uint64_t lowPt = 0;
  std::uint64_t highPt = 0;
  std::uint64_t zdc1nOr = 0;
  std::uint64_t zdc1nXor = 0;
  std::uint64_t zdc1nAsymXor = 0;
};

struct PathCounts {
  std::uint64_t seen = 0;
  std::uint64_t accepted = 0;
  bool containsZeroBias = false;
  bool containsZdc = false;
  bool containsJet = false;
  bool containsUpc = false;
  bool containsLowPt = false;
  bool containsHighPt = false;
};

struct TrackSummary {
  bool valid = false;
  std::uint32_t total = 0;
  std::uint32_t charged = 0;
  std::uint32_t highPurity = 0;
  float leadingChargedPt = -1.0f;
  float leadingChargedEta = 999.0f;
  float leadingHighPurityPt = -1.0f;
  float leadingHighPurityEta = 999.0f;
};

void addFlags(CountSet& counts, const bool hltValid, const TriggerFlags& flags) {
  ++counts.events;
  if (hltValid) {
    ++counts.hltValid;
  }
  if (flags.any) {
    ++counts.anyHlt;
  }
  if (flags.zeroBias) {
    ++counts.zeroBias;
  }
  if (flags.zdc) {
    ++counts.zdc;
  }
  if (flags.jet) {
    ++counts.jet;
  }
  if (flags.upc) {
    ++counts.upc;
  }
  if (flags.lowPt) {
    ++counts.lowPt;
  }
  if (flags.highPt) {
    ++counts.highPt;
  }
  if (flags.zdc1nOr) {
    ++counts.zdc1nOr;
  }
  if (flags.zdc1nXor) {
    ++counts.zdc1nXor;
  }
  if (flags.zdc1nAsymXor) {
    ++counts.zdc1nAsymXor;
  }
}
}  // namespace

class TriggerDenominatorSidecarProducer : public edm::one::EDAnalyzer<edm::one::SharedResources> {
public:
  explicit TriggerDenominatorSidecarProducer(const edm::ParameterSet& config)
      : triggerToken_(consumes<edm::TriggerResults>(config.getParameter<edm::InputTag>("triggerResults"))),
        hiPixelTracksToken_(
            consumes<pat::PackedCandidateCollection>(config.getParameter<edm::InputTag>("hiPixelTracks"))),
        packedPFCandidatesToken_(
            consumes<pat::PackedCandidateCollection>(config.getParameter<edm::InputTag>("packedPFCandidates"))),
        lostTracksToken_(consumes<pat::PackedCandidateCollection>(config.getParameter<edm::InputTag>("lostTracks"))),
        ptEdges_(config.getParameter<std::vector<double>>("leadingTrackPtBins")),
        etaEdges_(config.getParameter<std::vector<double>>("leadingTrackEtaBins")),
        eventSampleMax_(config.getParameter<unsigned int>("eventSampleMax")) {
    usesResource("TFileService");
  }

  void beginJob() override {
    edm::Service<TFileService> fileService;

    summaryTree_ = fileService->make<TTree>("summary", "Trigger denominator sidecar summary");
    summaryTree_->Branch("totalEvents", &summaryCounts_.events, "totalEvents/l");
    summaryTree_->Branch("hltValidEvents", &summaryCounts_.hltValid, "hltValidEvents/l");
    summaryTree_->Branch("anyHltAcceptEvents", &summaryCounts_.anyHlt, "anyHltAcceptEvents/l");
    summaryTree_->Branch("zeroBiasAcceptEvents", &summaryCounts_.zeroBias, "zeroBiasAcceptEvents/l");
    summaryTree_->Branch("zdcAcceptEvents", &summaryCounts_.zdc, "zdcAcceptEvents/l");
    summaryTree_->Branch("jetAcceptEvents", &summaryCounts_.jet, "jetAcceptEvents/l");
    summaryTree_->Branch("upcAcceptEvents", &summaryCounts_.upc, "upcAcceptEvents/l");
    summaryTree_->Branch("lowPtAcceptEvents", &summaryCounts_.lowPt, "lowPtAcceptEvents/l");
    summaryTree_->Branch("highPtAcceptEvents", &summaryCounts_.highPt, "highPtAcceptEvents/l");
    summaryTree_->Branch("zdc1nOrAcceptEvents", &summaryCounts_.zdc1nOr, "zdc1nOrAcceptEvents/l");
    summaryTree_->Branch("zdc1nXorAcceptEvents", &summaryCounts_.zdc1nXor, "zdc1nXorAcceptEvents/l");
    summaryTree_->Branch("zdc1nAsymXorAcceptEvents", &summaryCounts_.zdc1nAsymXor, "zdc1nAsymXorAcceptEvents/l");

    lumiTree_ = fileService->make<TTree>("lumiSummary", "Run-lumisection trigger denominator counts");
    lumiTree_->Branch("run", &outRun_, "run/i");
    lumiTree_->Branch("lumi", &outLumi_, "lumi/i");
    branchCountSet(lumiTree_, lumiCountsOut_);

    binTree_ = fileService->make<TTree>("leadingTrackBins", "Leading high-purity hiPixelTrack trigger counts");
    binTree_->Branch("ptBin", &outPtBin_, "ptBin/I");
    binTree_->Branch("etaBin", &outEtaBin_, "etaBin/I");
    binTree_->Branch("ptLow", &outPtLow_, "ptLow/F");
    binTree_->Branch("ptHigh", &outPtHigh_, "ptHigh/F");
    binTree_->Branch("etaLow", &outEtaLow_, "etaLow/F");
    binTree_->Branch("etaHigh", &outEtaHigh_, "etaHigh/F");
    branchCountSet(binTree_, binCountsOut_);

    pathTree_ = fileService->make<TTree>("triggerPathCounts", "HLT path accept counts");
    pathTree_->Branch("pathName", &outPathName_);
    pathTree_->Branch("eventsSeen", &outPathSeen_, "eventsSeen/l");
    pathTree_->Branch("eventsAccepted", &outPathAccepted_, "eventsAccepted/l");
    pathTree_->Branch("containsZeroBias", &outPathContainsZeroBias_, "containsZeroBias/O");
    pathTree_->Branch("containsZdc", &outPathContainsZdc_, "containsZdc/O");
    pathTree_->Branch("containsJet", &outPathContainsJet_, "containsJet/O");
    pathTree_->Branch("containsUpc", &outPathContainsUpc_, "containsUpc/O");
    pathTree_->Branch("containsLowPt", &outPathContainsLowPt_, "containsLowPt/O");
    pathTree_->Branch("containsHighPt", &outPathContainsHighPt_, "containsHighPt/O");

    eventSampleTree_ = fileService->make<TTree>("eventSample", "Bounded event-level validation sample");
    eventSampleTree_->Branch("run", &sampleRun_, "run/i");
    eventSampleTree_->Branch("lumi", &sampleLumi_, "lumi/i");
    eventSampleTree_->Branch("event", &sampleEvent_, "event/l");
    eventSampleTree_->Branch("hltValid", &sampleHltValid_, "hltValid/O");
    eventSampleTree_->Branch("acceptZeroBias", &sampleFlags_.zeroBias, "acceptZeroBias/O");
    eventSampleTree_->Branch("acceptZdc", &sampleFlags_.zdc, "acceptZdc/O");
    eventSampleTree_->Branch("acceptJet", &sampleFlags_.jet, "acceptJet/O");
    eventSampleTree_->Branch("acceptLowPt", &sampleFlags_.lowPt, "acceptLowPt/O");
    eventSampleTree_->Branch("acceptHighPt", &sampleFlags_.highPt, "acceptHighPt/O");
    eventSampleTree_->Branch("hiPixelTracksTotal", &sampleHiPixel_.total, "hiPixelTracksTotal/i");
    eventSampleTree_->Branch("hiPixelTracksHighPurity", &sampleHiPixel_.highPurity, "hiPixelTracksHighPurity/i");
    eventSampleTree_->Branch("hiPixelLeadingHighPurityPt", &sampleHiPixel_.leadingHighPurityPt,
                             "hiPixelLeadingHighPurityPt/F");
    eventSampleTree_->Branch("hiPixelLeadingHighPurityEta", &sampleHiPixel_.leadingHighPurityEta,
                             "hiPixelLeadingHighPurityEta/F");
    eventSampleTree_->Branch("packedPFCandidatesTotal", &samplePacked_.total, "packedPFCandidatesTotal/i");
    eventSampleTree_->Branch("lostTracksTotal", &sampleLost_.total, "lostTracksTotal/i");
  }

  void analyze(const edm::Event& event, const edm::EventSetup&) override {
    const auto eventId = event.id();
    TriggerFlags flags;
    bool hltValid = false;
    edm::Handle<edm::TriggerResults> triggerResults;
    event.getByToken(triggerToken_, triggerResults);
    if (triggerResults.isValid()) {
      hltValid = true;
      const edm::TriggerNames& names = event.triggerNames(*triggerResults);
      for (unsigned int index = 0; index < triggerResults->size(); ++index) {
        const std::string pathName = names.triggerName(index);
        const std::string lowerName = lowerCopy(pathName);
        const bool accepted = triggerResults->accept(index);
        auto& counts = pathCounts_[pathName];
        counts.containsZeroBias = counts.containsZeroBias || contains(lowerName, "zerobias");
        counts.containsZdc = counts.containsZdc || contains(lowerName, "zdc");
        counts.containsJet = counts.containsJet || contains(lowerName, "jet");
        counts.containsUpc = counts.containsUpc || contains(lowerName, "upc");
        counts.containsLowPt = counts.containsLowPt ||
                               (contains(lowerName, "hiupc_zdc1nor") &&
                                (contains(lowerName, "singlepixeltracklowpt") ||
                                 contains(lowerName, "minpixelcluster400_maxpixelcluster10000")));
        counts.containsHighPt = counts.containsHighPt || contains(lowerName, "hiupc_singlejet8_zdc1n");
        ++counts.seen;
        if (!accepted) {
          continue;
        }
        ++counts.accepted;
        flags.any = true;
        flags.zeroBias = flags.zeroBias || counts.containsZeroBias;
        flags.zdc = flags.zdc || counts.containsZdc;
        flags.jet = flags.jet || counts.containsJet;
        flags.upc = flags.upc || counts.containsUpc;
        flags.lowPt = flags.lowPt || counts.containsLowPt;
        flags.highPt = flags.highPt || counts.containsHighPt;
        flags.zdc1nOr = flags.zdc1nOr || contains(lowerName, "zdc1nor");
        flags.zdc1nXor = flags.zdc1nXor || contains(lowerName, "zdc1nxor");
        flags.zdc1nAsymXor = flags.zdc1nAsymXor || contains(lowerName, "zdc1nasymxor");
      }
    }

    edm::Handle<pat::PackedCandidateCollection> hiPixelTracks;
    edm::Handle<pat::PackedCandidateCollection> packedCandidates;
    edm::Handle<pat::PackedCandidateCollection> lostTracks;
    event.getByToken(hiPixelTracksToken_, hiPixelTracks);
    event.getByToken(packedPFCandidatesToken_, packedCandidates);
    event.getByToken(lostTracksToken_, lostTracks);

    const TrackSummary hiPixel = summarizeCandidates(hiPixelTracks);
    const TrackSummary packed = summarizeCandidates(packedCandidates);
    const TrackSummary lost = summarizeCandidates(lostTracks);
    const int ptBin = binIndex(hiPixel.leadingHighPurityPt, ptEdges_);
    const int etaBin = binIndex(hiPixel.leadingHighPurityEta, etaEdges_);

    addFlags(summaryCounts_, hltValid, flags);
    addFlags(lumiCounts_[{eventId.run(), eventId.luminosityBlock()}], hltValid, flags);
    addFlags(binCounts_[{ptBin, etaBin}], hltValid, flags);

    if (eventSampleFilled_ < eventSampleMax_) {
      sampleRun_ = eventId.run();
      sampleLumi_ = eventId.luminosityBlock();
      sampleEvent_ = eventId.event();
      sampleHltValid_ = hltValid;
      sampleFlags_ = flags;
      sampleHiPixel_ = hiPixel;
      samplePacked_ = packed;
      sampleLost_ = lost;
      eventSampleTree_->Fill();
      ++eventSampleFilled_;
    }
  }

  void endJob() override {
    summaryTree_->Fill();

    for (const auto& [key, counts] : lumiCounts_) {
      outRun_ = key.first;
      outLumi_ = key.second;
      lumiCountsOut_ = counts;
      lumiTree_->Fill();
    }

    for (const auto& [key, counts] : binCounts_) {
      outPtBin_ = key.first;
      outEtaBin_ = key.second;
      outPtLow_ = edgeLow(ptEdges_, outPtBin_);
      outPtHigh_ = edgeHigh(ptEdges_, outPtBin_);
      outEtaLow_ = edgeLow(etaEdges_, outEtaBin_);
      outEtaHigh_ = edgeHigh(etaEdges_, outEtaBin_);
      binCountsOut_ = counts;
      binTree_->Fill();
    }

    for (const auto& [pathName, counts] : pathCounts_) {
      outPathName_ = pathName;
      outPathSeen_ = counts.seen;
      outPathAccepted_ = counts.accepted;
      outPathContainsZeroBias_ = counts.containsZeroBias;
      outPathContainsZdc_ = counts.containsZdc;
      outPathContainsJet_ = counts.containsJet;
      outPathContainsUpc_ = counts.containsUpc;
      outPathContainsLowPt_ = counts.containsLowPt;
      outPathContainsHighPt_ = counts.containsHighPt;
      pathTree_->Fill();
    }
  }

private:
  static void branchCountSet(TTree* tree, CountSet& counts) {
    tree->Branch("events", &counts.events, "events/l");
    tree->Branch("hltValid", &counts.hltValid, "hltValid/l");
    tree->Branch("anyHltAccept", &counts.anyHlt, "anyHltAccept/l");
    tree->Branch("zeroBiasAccept", &counts.zeroBias, "zeroBiasAccept/l");
    tree->Branch("zdcAccept", &counts.zdc, "zdcAccept/l");
    tree->Branch("jetAccept", &counts.jet, "jetAccept/l");
    tree->Branch("upcAccept", &counts.upc, "upcAccept/l");
    tree->Branch("lowPtAccept", &counts.lowPt, "lowPtAccept/l");
    tree->Branch("highPtAccept", &counts.highPt, "highPtAccept/l");
    tree->Branch("zdc1nOrAccept", &counts.zdc1nOr, "zdc1nOrAccept/l");
    tree->Branch("zdc1nXorAccept", &counts.zdc1nXor, "zdc1nXorAccept/l");
    tree->Branch("zdc1nAsymXorAccept", &counts.zdc1nAsymXor, "zdc1nAsymXorAccept/l");
  }

  static float edgeLow(const std::vector<double>& edges, const int index) {
    if (index < 0 || static_cast<std::size_t>(index) >= edges.size()) {
      return -999.0f;
    }
    return static_cast<float>(edges[index]);
  }

  static float edgeHigh(const std::vector<double>& edges, const int index) {
    if (index < 0) {
      return -999.0f;
    }
    const std::size_t upper = static_cast<std::size_t>(index) + 1;
    if (upper >= edges.size()) {
      return 999999.0f;
    }
    return static_cast<float>(edges[upper]);
  }

  static TrackSummary summarizeCandidates(const edm::Handle<pat::PackedCandidateCollection>& handle) {
    TrackSummary out;
    if (!handle.isValid()) {
      return out;
    }
    out.valid = true;
    out.total = handle->size();
    for (const auto& candidate : *handle) {
      if (candidate.charge() == 0) {
        continue;
      }
      ++out.charged;
      const float pt = candidate.pt();
      const float eta = candidate.eta();
      if (pt > out.leadingChargedPt) {
        out.leadingChargedPt = pt;
        out.leadingChargedEta = eta;
      }
      if (!candidate.trackHighPurity()) {
        continue;
      }
      ++out.highPurity;
      if (pt > out.leadingHighPurityPt) {
        out.leadingHighPurityPt = pt;
        out.leadingHighPurityEta = eta;
      }
    }
    return out;
  }

  const edm::EDGetTokenT<edm::TriggerResults> triggerToken_;
  const edm::EDGetTokenT<pat::PackedCandidateCollection> hiPixelTracksToken_;
  const edm::EDGetTokenT<pat::PackedCandidateCollection> packedPFCandidatesToken_;
  const edm::EDGetTokenT<pat::PackedCandidateCollection> lostTracksToken_;
  const std::vector<double> ptEdges_;
  const std::vector<double> etaEdges_;
  const unsigned int eventSampleMax_;

  TTree* summaryTree_ = nullptr;
  TTree* lumiTree_ = nullptr;
  TTree* binTree_ = nullptr;
  TTree* pathTree_ = nullptr;
  TTree* eventSampleTree_ = nullptr;

  CountSet summaryCounts_;
  CountSet lumiCountsOut_;
  CountSet binCountsOut_;
  std::map<std::pair<std::uint32_t, std::uint32_t>, CountSet> lumiCounts_;
  std::map<std::pair<int, int>, CountSet> binCounts_;
  std::map<std::string, PathCounts> pathCounts_;

  std::uint32_t outRun_ = 0;
  std::uint32_t outLumi_ = 0;
  int outPtBin_ = -1;
  int outEtaBin_ = -1;
  float outPtLow_ = -999.0f;
  float outPtHigh_ = -999.0f;
  float outEtaLow_ = -999.0f;
  float outEtaHigh_ = -999.0f;

  std::string outPathName_;
  std::uint64_t outPathSeen_ = 0;
  std::uint64_t outPathAccepted_ = 0;
  bool outPathContainsZeroBias_ = false;
  bool outPathContainsZdc_ = false;
  bool outPathContainsJet_ = false;
  bool outPathContainsUpc_ = false;
  bool outPathContainsLowPt_ = false;
  bool outPathContainsHighPt_ = false;

  std::uint32_t sampleRun_ = 0;
  std::uint32_t sampleLumi_ = 0;
  std::uint64_t sampleEvent_ = 0;
  bool sampleHltValid_ = false;
  TriggerFlags sampleFlags_;
  TrackSummary sampleHiPixel_;
  TrackSummary samplePacked_;
  TrackSummary sampleLost_;
  unsigned int eventSampleFilled_ = 0;
};

DEFINE_FWK_MODULE(TriggerDenominatorSidecarProducer);
