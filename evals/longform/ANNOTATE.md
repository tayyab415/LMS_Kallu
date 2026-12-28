# Independent lecture annotation

Work only from the assigned plain-text packet in `.local/lectures/annotate/`. Use seconds as printed, including decimals. Do not open the app, study items, system predictions, evaluation code or another annotator's labels. Keep test labels sealed from developers until the configuration is frozen. Use the English timeline for all three languages. Some Hindi recordings use a different clock.

Save one UTF-8 file per lecture as `<lesson>.json` following [the schema](annotations.schema.json). Put development and test files in separate directories. A synthetic example of the format follows.

```json
{
  "lesson": "garden",
  "boundaries": [183.5, 452],
  "probes": [
    {"id":"a1","lang":"en","query":"Why does the grower shade the seedlings?","evidence":[201.2,210.7],"reason":"The first explanation of leaf damage."},
    {"id":"n1","lang":"hinglish","query":"Ghar ke andar kaunsa grow lamp lagana chahiye?","evidence":null,"reason":"Only outdoor beds are discussed."}
  ]
}
```

1. Read the entire packet. Mark each meaningful change of teaching goal or worked problem at the first cue of the new section. Use a new part when a learner could reasonably jump there to study separately. Ignore greetings, filler, slide changes and brief asides. Aim for coherent units of roughly 2–6 minutes, allowing exceptions when the speaker stays on one idea. Give strictly increasing **interior** starts only, omitting 0 and the lesson end.
2. Write **12 distinct answerable questions**, four each in English (`en`), Hindi in Devanagari (`hi`) and natural Roman-script Hindi mixed with English (`hinglish`). Spread them across the lesson and include worked steps, reasoning and applications. No translated duplicates, time hints, copied strings of five or more words, or questions requiring an unseen diagram.
3. For each, mark the first minimal self-sufficient evidence interval. Use the start of its first cue and end of its last cue, ideally one or two adjacent cues within 24 seconds. Choose a first occurrence at least 120 seconds in. Check earlier lines for other answers and revise an ambiguous question. Do not shorten evidence to meet a time target. If in doubt, pick a clearer question. Caption mistakes are possible.
4. Write **six plausible but absent questions**, two per language. Stay close to the subject, e.g. an alternative method or example never discussed. Recheck the full packet for synonyms, implied answers or later coverage. Use JSON null for evidence. Make IDs unique within each file. Add a brief original reason for your choice where useful. Never copy transcript passages into labels.
5. Check that the script matches the language, intervals are ordered and within the packet, and the question stands alone. Have a second reader adjudicate uncertain labels blind to system output before sealing. Return only the JSON and flag any unusable packet separately.
