# Format profiles and regression matrix

| Format | Accepted contract | Test / restriction |
|---|---|---|
| JCAMP-DX .dx/.jdx | 4.x, 5.x AFFN/PAC single block, XYDATA X++(Y..Y), XYPOINTS or PEAK TABLE | Synthetic reference; signs, scaling, anchors, point count. SQZ/DIF/DUP, LINK/NTUPLES and complex records rejected; NIST authentic qualification held for rights. |
| CSV / TSV / TXT | exactly x,y header; UTF-8, comma or tab | Synthetic tests; separate real Grainit matrix adapter |
| RRUFF ASCII | explicit XY pairs, labeled units, END | Synthetic; real RRUFF not qualified |
| JSON | explicit x/y, units, technique, optional metadata | Synthetic + property-based tests; duplicate keys rejected |
| XML | spectrum element with x/y and units, no DTD/entities | Synthetic |
| XLSX | two columns x,y, first sheet; bounded archive | Synthetic; Grainit metadata workbook separately read |
| HDF5 | /x and /y numeric arrays, no external/virtual links | Synthetic |
| NPY | numeric Nx2, no pickle | Synthetic |
| Arrow IPC / Parquet | exact x,y numeric columns, bounded rows | Synthetic; Parquet local silver output |
| SPC / OPUS / mzML / mzXML / MGF / chromatography | unsupported | Deferred pending documentation, rights, independent fixtures |

Scientific comparability is not implied by parser compatibility. Preserve axis orientation, original unit strings, instrument metadata and original bytes. Strict parsing rejects missing units; unit dimensionality is checked using Pint, not converted automatically. RRUFF files without explicitly documented units require specialized metadata mapping. No silent conversion to absorbance.

Independent check: jcamp 1.3.2 reader and SpectraBridge agreed on both numerical axes for the synthetic AFFN test fixture. 38 tests passed; parser statement coverage 97%. This does not establish authentic NIST conformance.
