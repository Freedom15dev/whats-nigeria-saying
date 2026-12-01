# Under the hood: the ten data traps

1. **Not a survey.** Online talk leans young, urban and connected. People offline, older and rural voices are missing.
2. **Search words shape results.** What we searched for decides what we found; results are reported by search word in data/processed/coverage_by_search_word.csv.
3. **Platform ranking.** 'Top' and 'relevance' are the platform's choice, not a random sample. We took the top 10 items per platform per month.
4. **Dates.** YouTube gives dates like '3 months ago'; 120 videos' exact dates were fetched one by one, and undated 'about 6 months ago' videos were dropped.
5. **Region leaks.** TikTok's Nigeria setting lets other countries in; rows without a Nigerian signal were dropped.
6. **Pidgin and auto-captions.** Captions turn 'don fall' into 'don't fall' and 'dey' into 'they'; negation can flip meaning. Pidgin fixes run before mood is read.
7. **Promoters and bots.** Paid praise and repeated texts inflate praise; promoters are reported as a range.
8. **Money claims are self-reported.** Users say; claims may be wrong or invented. Nothing was checked against anyone's account.
9. **Official vs street rate.** Every chart uses the official CBN rate. The street (parallel) rate is not in this data.
10. **Correlation is not cause.** When talk and the economy move together, we describe the timing only.
