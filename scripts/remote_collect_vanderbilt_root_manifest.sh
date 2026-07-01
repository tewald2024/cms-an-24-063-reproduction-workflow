#!/usr/bin/env bash
set -u

xrd="root://xrootd-vanderbilt.sites.opensciencegrid.org"
base="/store/user/jdlang/Run3_PbPbUPC/Forest_2023_Jan2024ReReco_2025Reforest"
tag="20260619"
out="/tmp/vanderbilt_reforest_20260212_root_file_manifest_${tag}.tsv"
counts="/tmp/vanderbilt_reforest_20260212_root_file_counts_${tag}.tsv"
err="/tmp/vanderbilt_reforest_20260212_root_file_manifest_${tag}.err"

: > "${out}"
: > "${counts}"
: > "${err}"

for i in $(seq 0 19); do
  hi="HIForward${i}"
  task="${base}/${hi}/crab_2023PbPbUPC_Jan2024ReReco_20260212Forest_${hi}"
  tsfile="/tmp/vanderbilt_${hi}_timestamps_${tag}.txt"
  timeout 30 xrdfs "${xrd}" ls "${task}" > "${tsfile}" 2>> "${err}"
  ts_status=$?
  ts_count=$(wc -l < "${tsfile}")
  echo "TIMESTAMP:${hi}:${ts_status}:${ts_count}"
  if [ "${ts_status}" -ne 0 ]; then
    printf "%s\t%s\t%s\t%s\t%s\n" "${hi}" "${task}" "TIMESTAMP_LIST_FAILED" "${ts_status}" "0" >> "${counts}"
    continue
  fi

  while IFS= read -r tsdir; do
    [ -n "${tsdir}" ] || continue
    leaffile="/tmp/vanderbilt_${hi}_leafdirs_${tag}.txt"
    timeout 30 xrdfs "${xrd}" ls "${tsdir}" > "${leaffile}" 2>> "${err}"
    leaf_status=$?
    leaf_count=$(wc -l < "${leaffile}")
    echo "LEAF:${hi}:${leaf_status}:${leaf_count}"
    if [ "${leaf_status}" -ne 0 ]; then
      printf "%s\t%s\t%s\t%s\t%s\n" "${hi}" "${tsdir}" "LEAF_LIST_FAILED" "${leaf_status}" "0" >> "${counts}"
      continue
    fi

    while IFS= read -r leaf; do
      [ -n "${leaf}" ] || continue
      files="/tmp/vanderbilt_${hi}_$(basename "${leaf}")_rootfiles_${tag}.txt"
      timeout 60 xrdfs "${xrd}" ls "${leaf}" > "${files}" 2>> "${err}"
      file_status=$?
      root_count=$(grep -c '[.]root$' "${files}" || true)
      printf "%s\t%s\t%s\t%s\t%s\n" "${hi}" "${tsdir}" "${leaf}" "${file_status}" "${root_count}" >> "${counts}"
      while IFS= read -r root_path; do
        case "${root_path}" in
          *.root)
            printf "%s\t%s\t%s\t%s\n" "${hi}" "${tsdir}" "${leaf}" "${root_path}" >> "${out}"
            ;;
        esac
      done < "${files}"
      echo "FILES:${hi}:$(basename "${leaf}"):${file_status}:${root_count}"
    done < "${leaffile}"
  done < "${tsfile}"
done

sort -k1,1V -k3,3V -k4,4V "${out}" > "/tmp/vanderbilt_reforest_20260212_root_file_manifest_${tag}.sorted.tsv"
sort -k1,1V -k3,3V "${counts}" > "/tmp/vanderbilt_reforest_20260212_root_file_counts_${tag}.sorted.tsv"

echo "ROOT_MANIFEST_LINES:$(wc -l < "/tmp/vanderbilt_reforest_20260212_root_file_manifest_${tag}.sorted.tsv")"
echo "ROOT_COUNTS_LINES:$(wc -l < "/tmp/vanderbilt_reforest_20260212_root_file_counts_${tag}.sorted.tsv")"
sha256sum \
  "/tmp/vanderbilt_reforest_20260212_root_file_manifest_${tag}.sorted.tsv" \
  "/tmp/vanderbilt_reforest_20260212_root_file_counts_${tag}.sorted.tsv" \
  "${err}"
