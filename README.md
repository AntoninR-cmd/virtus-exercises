# Virtus exercise dataset

Exercise library used by the Virtus workout app: 979 exercises with names in English, French and Spanish, muscles, equipment and tracking type. No images or videos.

- `exercises_v1.json`: the dataset (`virtus.exercises`, schema version 1). Each entry keeps its original license, authors and source URL in `source`.
- `wger_extract.py`: the script that builds the dataset from the public [wger](https://wger.de) API. It keeps only CC0, CC-BY and CC-BY-SA content.
- `exercises_overrides.json`: Virtus additions: French and Spanish translations, common exercises, generator mapping.

## License and attribution

Exercise data from **wger** (https://wger.de), by the wger community, adapted by Virtus. Each exercise keeps the license listed in its `source.license` field: CC-BY-SA 4.0, CC-BY-SA 3.0 or CC0 1.0.

Virtus adaptations (translations, taxonomy, selection) and the dataset as a whole are licensed under **[CC-BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)**. See `LICENSE.md`.

The `wger_extract.py` script is provided under the same terms for simplicity.
