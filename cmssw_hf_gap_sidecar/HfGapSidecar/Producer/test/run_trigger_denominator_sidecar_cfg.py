import FWCore.ParameterSet.Config as cms
from FWCore.ParameterSet.VarParsing import VarParsing


options = VarParsing("analysis")
options.register(
    "sidecarOutputFile",
    "trigger_denominator_sidecar.root",
    VarParsing.multiplicity.singleton,
    VarParsing.varType.string,
    "Output ROOT sidecar file.",
)
options.register(
    "eventSampleMax",
    1000,
    VarParsing.multiplicity.singleton,
    VarParsing.varType.int,
    "Maximum number of event-level validation rows per job.",
)
options.parseArguments()

process = cms.Process("TRIGDENOM")

process.source = cms.Source(
    "PoolSource",
    fileNames=cms.untracked.vstring(options.inputFiles),
)
process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(options.maxEvents))

process.TFileService = cms.Service(
    "TFileService",
    fileName=cms.string(options.sidecarOutputFile),
)

process.triggerDenominatorSidecar = cms.EDAnalyzer(
    "TriggerDenominatorSidecarProducer",
    triggerResults=cms.InputTag("TriggerResults", "", "HLT"),
    hiPixelTracks=cms.InputTag("hiPixelTracks", "", "RECO"),
    packedPFCandidates=cms.InputTag("packedPFCandidates", "", "RECO"),
    lostTracks=cms.InputTag("lostTracks", "", "RECO"),
    leadingTrackPtBins=cms.vdouble(0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 12.0, 20.0, 50.0),
    leadingTrackEtaBins=cms.vdouble(-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0),
    eventSampleMax=cms.uint32(options.eventSampleMax),
)

process.p = cms.Path(process.triggerDenominatorSidecar)
