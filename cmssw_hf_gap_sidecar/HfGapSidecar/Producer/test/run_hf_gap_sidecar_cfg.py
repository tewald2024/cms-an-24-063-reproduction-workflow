import FWCore.ParameterSet.Config as cms
from FWCore.ParameterSet.VarParsing import VarParsing


options = VarParsing("analysis")
options.register(
    "sidecarOutputFile",
    "hf_gap_sidecar.root",
    VarParsing.multiplicity.singleton,
    VarParsing.varType.string,
    "Output ROOT sidecar file.",
)
options.register(
    "etaMinAbs",
    3.0,
    VarParsing.multiplicity.singleton,
    VarParsing.varType.float,
    "Minimum absolute eta for HF PF candidate gap calculation.",
)
options.register(
    "etaMaxAbs",
    5.2,
    VarParsing.multiplicity.singleton,
    VarParsing.varType.float,
    "Maximum absolute eta for HF PF candidate gap calculation.",
)
options.register(
    "hfPlusGapThresholdGeV",
    9.2,
    VarParsing.multiplicity.singleton,
    VarParsing.varType.float,
    "HF+ gap threshold from the UPC foresting/trigger-study convention.",
)
options.register(
    "hfMinusGapThresholdGeV",
    8.6,
    VarParsing.multiplicity.singleton,
    VarParsing.varType.float,
    "HF- gap threshold from the UPC foresting/trigger-study convention.",
)
options.parseArguments()

process = cms.Process("HFGAP")

process.source = cms.Source(
    "PoolSource",
    fileNames=cms.untracked.vstring(options.inputFiles),
)
process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(options.maxEvents))

process.TFileService = cms.Service(
    "TFileService",
    fileName=cms.string(options.sidecarOutputFile),
)

process.hfGapSidecar = cms.EDAnalyzer(
    "HfGapSidecarProducer",
    packedPFCandidates=cms.InputTag("packedPFCandidates", "", "PAT"),
    etaMin=cms.double(options.etaMinAbs),
    etaMax=cms.double(options.etaMaxAbs),
    hfPlusGapThresholdGeV=cms.double(options.hfPlusGapThresholdGeV),
    hfMinusGapThresholdGeV=cms.double(options.hfMinusGapThresholdGeV),
)

process.p = cms.Path(process.hfGapSidecar)
