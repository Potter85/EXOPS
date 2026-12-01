# EXOPS v0.4.7 preview 5

This experimental release improves the Hot Start CL650 fuel indication and the SimBrief OFP viewer.

- For the CL650, fuel on board uses four FSCU 1 quantities, with a complete same-controller L-DCU-2 relay as a fallback. No generic total is substituted when the CL650 indication is unavailable. The values were compared with EICAS in one observation; ARINC validity flags and additional fuel levels still need live verification. Compare the indicated quantity with EICAS before using the uplift estimate.
- OFP PDF pages are rendered locally as images with Poppler, allowing AviTab to display them without a PDF browser plugin. The temporary PDF handling is unchanged.
- The Debian package installs the required `poppler-utils` dependency. The assumed fuel density remains editable; it is not read from a live dataref.

For flight simulation only. The PDF viewer and CL650 indications still require testing in the simulator.
