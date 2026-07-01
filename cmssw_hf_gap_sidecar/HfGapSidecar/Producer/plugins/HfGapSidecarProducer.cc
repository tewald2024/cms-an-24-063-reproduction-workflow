#include <algorithm>
#include <cstdint>

#include "CommonTools/UtilAlgos/interface/TFileService.h"
#include "DataFormats/PatCandidates/interface/PackedCandidate.h"
#include "FWCore/Framework/interface/Event.h"
#include "FWCore/Framework/interface/Frameworkfwd.h"
#include "FWCore/Framework/interface/MakerMacros.h"
#include "FWCore/Framework/interface/one/EDAnalyzer.h"
#include "FWCore/ParameterSet/interface/ParameterSet.h"
#include "FWCore/ServiceRegistry/interface/Service.h"
#include "TTree.h"

class HfGapSidecarProducer : public edm::one::EDAnalyzer<edm::one::SharedResources> {
public:
  explicit HfGapSidecarProducer(const edm::ParameterSet& config)
      : packedToken_(consumes<pat::PackedCandidateCollection>(config.getParameter<edm::InputTag>("packedPFCandidates"))),
        etaMin_(config.getParameter<double>("etaMin")),
        etaMax_(config.getParameter<double>("etaMax")),
        hfPlusGapThresholdGeV_(config.getParameter<double>("hfPlusGapThresholdGeV")),
        hfMinusGapThresholdGeV_(config.getParameter<double>("hfMinusGapThresholdGeV")) {
    usesResource("TFileService");
  }

  void beginJob() override {
    edm::Service<TFileService> fileService;
    tree_ = fileService->make<TTree>("hfGapSidecar", "HF rapidity-gap sidecar from packedPFCandidates");

    tree_->Branch("run", &run_, "run/i");
    tree_->Branch("lumi", &lumi_, "lumi/i");
    tree_->Branch("evt", &evt_, "evt/l");
    tree_->Branch("event", &evt_, "event/l");
    tree_->Branch("nPackedPFCandidates", &nPackedPFCandidates_, "nPackedPFCandidates/i");
    tree_->Branch("nHFPFPlus", &nHFPFPlus_, "nHFPFPlus/i");
    tree_->Branch("nHFPFMinus", &nHFPFMinus_, "nHFPFMinus/i");
    tree_->Branch("HFEMaxPlus", &hfEMaxPlus_, "HFEMaxPlus/F");
    tree_->Branch("HFEMaxMinus", &hfEMaxMinus_, "HFEMaxMinus/F");
    tree_->Branch("hiHFPlus_pf", &hfEMaxPlus_, "hiHFPlus_pf/F");
    tree_->Branch("hiHFMinus_pf", &hfEMaxMinus_, "hiHFMinus_pf/F");
    tree_->Branch("gapgammaN", &gapgammaN_, "gapgammaN/O");
    tree_->Branch("gapNgamma", &gapNgamma_, "gapNgamma/O");
    tree_->Branch("hfPlusGapThresholdGeV", &hfPlusGapThresholdGeVOut_, "hfPlusGapThresholdGeV/F");
    tree_->Branch("hfMinusGapThresholdGeV", &hfMinusGapThresholdGeVOut_, "hfMinusGapThresholdGeV/F");
    tree_->Branch("etaMinAbs", &etaMinOut_, "etaMinAbs/F");
    tree_->Branch("etaMaxAbs", &etaMaxOut_, "etaMaxAbs/F");
  }

  void analyze(const edm::Event& event, const edm::EventSetup&) override {
    run_ = event.id().run();
    lumi_ = event.id().luminosityBlock();
    evt_ = event.id().event();

    nPackedPFCandidates_ = 0;
    nHFPFPlus_ = 0;
    nHFPFMinus_ = 0;
    hfEMaxPlus_ = 0.0f;
    hfEMaxMinus_ = 0.0f;

    edm::Handle<pat::PackedCandidateCollection> packedCandidates;
    event.getByToken(packedToken_, packedCandidates);

    if (packedCandidates.isValid()) {
      nPackedPFCandidates_ = packedCandidates->size();
      for (const auto& candidate : *packedCandidates) {
        const double eta = candidate.eta();
        const double absEta = std::abs(eta);
        if (!(absEta > etaMin_ && absEta < etaMax_)) {
          continue;
        }
        const float energy = static_cast<float>(candidate.energy());
        if (eta > 0.0) {
          ++nHFPFPlus_;
          hfEMaxPlus_ = std::max(hfEMaxPlus_, energy);
        } else if (eta < 0.0) {
          ++nHFPFMinus_;
          hfEMaxMinus_ = std::max(hfEMaxMinus_, energy);
        }
      }
    }

    gapgammaN_ = hfEMaxPlus_ < hfPlusGapThresholdGeV_;
    gapNgamma_ = hfEMaxMinus_ < hfMinusGapThresholdGeV_;
    hfPlusGapThresholdGeVOut_ = static_cast<float>(hfPlusGapThresholdGeV_);
    hfMinusGapThresholdGeVOut_ = static_cast<float>(hfMinusGapThresholdGeV_);
    etaMinOut_ = static_cast<float>(etaMin_);
    etaMaxOut_ = static_cast<float>(etaMax_);
    tree_->Fill();
  }

private:
  const edm::EDGetTokenT<pat::PackedCandidateCollection> packedToken_;
  const double etaMin_;
  const double etaMax_;
  const double hfPlusGapThresholdGeV_;
  const double hfMinusGapThresholdGeV_;

  TTree* tree_ = nullptr;
  std::uint32_t run_ = 0;
  std::uint32_t lumi_ = 0;
  std::uint64_t evt_ = 0;
  std::uint32_t nPackedPFCandidates_ = 0;
  std::uint32_t nHFPFPlus_ = 0;
  std::uint32_t nHFPFMinus_ = 0;
  float hfEMaxPlus_ = 0.0f;
  float hfEMaxMinus_ = 0.0f;
  bool gapgammaN_ = false;
  bool gapNgamma_ = false;
  float hfPlusGapThresholdGeVOut_ = 0.0f;
  float hfMinusGapThresholdGeVOut_ = 0.0f;
  float etaMinOut_ = 0.0f;
  float etaMaxOut_ = 0.0f;
};

DEFINE_FWK_MODULE(HfGapSidecarProducer);
