from CRABClient.UserUtilities import config
from CRABClient.UserUtilities import getUsername


config = config()
username = getUsername()

request_name = "__REQUEST_NAME__"
input_dataset = "__INPUT_DATASET__"

config.General.requestName = request_name
config.General.workArea = "__WORK_AREA__"
config.General.transferOutputs = True
config.General.transferLogs = False

config.JobType.pluginName = "Analysis"
config.JobType.psetName = "HfGapSidecar/Producer/test/run_trigger_denominator_sidecar_cfg.py"
config.JobType.maxMemoryMB = 2500
config.JobType.maxJobRuntimeMin = 720
config.JobType.allowUndistributedCMSSW = True
config.JobType.pyCfgParams = [
    "sidecarOutputFile=trigger_denominator_sidecar.root",
    "eventSampleMax=1000",
]

config.Data.inputDataset = input_dataset
config.Data.inputDBS = "global"
config.Data.splitting = "FileBased"
config.Data.unitsPerJob = 1
config.Data.totalUnits = -1
config.Data.publication = False
config.Data.allowNonValidInputDataset = True
config.Data.outLFNDirBase = "__OUTPUT_LFN_DIR_BASE__" % username

config.Site.storageSite = "__STORAGE_SITE__"
