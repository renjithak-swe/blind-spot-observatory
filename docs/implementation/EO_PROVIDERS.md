# EO providers: Earth Search first, Copernicus kept (owner item 5, D-F-5)

Earth Search (Element 84) is the first provider for real processing. It needs no credentials.
The Copernicus Data Space adapter stays configured and tested. The first real NDVI job is still
an M04/M05 milestone. The M02 storage check (`scripts/storage_check.py`) ran one real Earth
Search NDVI job only to prove the storage and tile chain. It is not a scientific result:
`scientific_validation` is `NOT_ASSESSED`.

| Aspect | Earth Search (`sentinel-2-l2a`) | Copernicus Data Space |
|---|---|---|
| Asset access | Public HTTPS COGs on `e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com`. Ranged reads, no credentials. | Assets are `s3://` (eodata) or the `zipper.dataspace.copernicus.eu` download, and both need credentials. BSO holds none. |
| How BSO shows unavailable assets | — | The asset check reports `AUTH_REQUIRED` or `NOT_HTTP_SCHEME` and never `AVAILABLE`. The worker refuses `s3://` and fails the job with `INPUT_NOT_FETCHABLE`. Nothing is substituted silently. |
| Item identity | Earth Search ids (e.g. `S2C_T43PGQ_20261123T052047_L2A`). | ESA product names (`S2C_MSIL2A_…`). |
| Cross-provider identity | The same acquisition has different ids in the two catalogues. BSO does not merge them. Each is evidence with its own provenance, and any equivalence must be stated as a linked claim (invariant 5). | |
| Radiometric calibration | DN to reflectance uses the processing-baseline offset: `(DN − 1000)/10000` for baseline ≥ 04.00, otherwise `DN/10000` (`worker/src/bso_worker/ndvi.py`). The offset applied is written to the manifest. **Still to verify in M05:** whether Earth Search item `raster:bands` scale/offset metadata matches the baseline rule for every item. | Same L2A product family, so the same rule applies. Not exercised, because there is no asset access. |
| Quality information | Scene `eo:cloud_cover` and `s2:*` properties. SCL band available as a COG. Scene cloud cover is not AOI usable coverage (invariant 9); AOI coverage belongs to M05. | Equivalent product metadata, plus the full SAFE quality masks once downloaded. |
| Provenance | The STAC item snapshot, asset hrefs and checksum of the published product go into the evidence version and processing manifest. | Same snapshot model at discovery. No processed products. |
| Licence | Copernicus Sentinel data terms. Earth Search redistributes it. | Copernicus Sentinel data terms. |

Revisit when: Copernicus credentials are approved (they would need server-side secret handling,
like the OIDC client secret), or when Earth Search changes its collection or asset hosting.
