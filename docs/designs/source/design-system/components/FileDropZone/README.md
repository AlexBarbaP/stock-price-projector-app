# FileDropZone

Dashed drop area for the Import screen's Upload step; a click opens the file picker (it is a labelled `<button>`/`<input type="file">`, keyboard reachable).

States: idle; drag-over (`primary` border on `target-source-subtle`); file detected (filename + success badge "Detected: DEGIRO Transactions"); rejected (InlineWarning error "Unrecognised file format. Nothing was imported." with the list of supported exports below).

Consumer provides: accepted types (`.csv`), onFile; detection result comes from the API.
