# Zero-GPU smoke-test data

The official corpus is intentionally not pre-populated with fabricated revisions or annotations.

Use the manifest schema in corpus/manifest.template.json to register ten logical documentation pages, each with three or four immutable Markdown snapshots. Every logical document must include a unique doc_id, canonical_uri, source_id, project and title. Every version must include:

- version_label and timezone-aware valid_from.
- source_url pinned to an immutable tag/commit/revision, plus source_revision.
- retrieved_at (download time; never substitute this for valid_from).
- valid_from_basis and a public valid_from_evidence URL documenting how the date was established.
- snapshot_path and SHA-256 of the exact local UTF-8 bytes.
- per-version license, license_url and attribution.

The source corpus is mixed-license. Review every selected file's license independently and only commit snapshots that may legally be redistributed. Do not infer a document's license from the dataset repository's overall license tag.

The VersionQA-Software dataset is a candidate source corpus because it publishes 882 document versions and per-file provenance/licensing. Its source corpus is mixed-license, so preserve the per-file license and original attribution; do not assume every file has the same license.

Dataset: https://huggingface.co/datasets/VersionRAG/VersionQA-Software

The benchmark's existing question set is not imported as VeriDiff gold questions. Draft questions for this experiment must be independently annotated against the selected snapshots.

Keep large or downloaded corpora outside Git where appropriate. Only commit a small, redistributable and license-cleared subset. Never commit restricted files or claim permission based only on a general dataset description.
