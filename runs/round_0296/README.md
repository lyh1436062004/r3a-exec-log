# Materials and evidence

The source presentation and its personalized exports stay local. The complete slide and speaker note changes are in source/deck_edits.json. The build script checks the input presentation by SHA-256. All examples on supplement slides 1 and 2 are illustrative expected answers. Only supplement slide 3 uses the existing, non-public paired text pilot.

## Reproduce from a local copy

- Python dependencies include lxml, python-pptx, PyMuPDF and for local WPS automation on Windows pywin32. The Word generator uses the Node docx package.
- From the source folder, supply the matching private template.pptx locally. Run python build.py defense, python export.py template defense, then python check.py. No other folder is scanned.
- Run node make.cjs and python exdoc.py writing oral to regenerate the two handouts.
- Copy the aggregate text_check.json from evidence into source. Run python extra.py, python export.py extra, then python checkextra.py to reproduce the supplement.
- To verify the aggregates without accessing a model, run python evidence/data_check.py PATH_TO_LOCAL_PAIRED_CSV OUTPUT_JSON. The export contains no raw examples.
- The independent bibliography, original source links and limits of the comparisons are in evidence/SUMMARY.md. The evidence folder records the retained reference set, plus four checked citation links.
