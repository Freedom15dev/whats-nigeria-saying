# Findings pack: What's Nigeria Saying? Money, the Naira & Nigerians

Built by `python -m src.story` from the pipeline's tables. Every number is computed; none is typed by hand.

## Contents

- `charts/`: the story charts in beat order (`beat1a_...`), each PNG with its numbers as CSV
- `findings_ranked.csv`: every finding with its n, source table, what it depends on and its strength
- `numbers.json` and `story_numbers.md`: every number the README uses
- `under_the_hood.md`: the ten data traps
- `glossary.md`: plain explanations of the terms

## Findings by strength

### Solid: lead with these

- Pidgin is rare in written money talk: 8% of TikTok posts, 3% on Reddit, 1% on YouTube (a floor: the language rule misses some Pidgin). *(n = 12,099; direct count or keyword measure, large n)*
- Dollar talk peaked in September (4.8% of posts); the official naira was strongest in September (₦1,327 per dollar). Other months: 1.6–2.5%. Robustness: without its single busiest thread, September is still 3.3% (still the highest month). *(n = 11,942; direct count or keyword measure, large n)*
- Of the money pressures people name, the naira and the dollar come up most (2.7% of posts a month on average), then food prices (2.0%) and rent and housing (1.7%). School fees barely appear (0.1%). *(n = 11,942; direct count or keyword measure, large n)*
- The 904 credits on the three platforms bought 12,099 clean posts: 23 per credit on TikTok, 16 on Reddit, 6 on YouTube. *(n = 904; direct count or keyword measure, large n)*
- Few app mentions take a side: of 340 mentions, 37 praise, 23 complain, 12 ask whether an app is safe. *(n = 340; direct count or keyword measure, large n)*
- The official rate went from ₦1,366 in June to ₦1,327 in September, then back to ₦1,350 in November (9 trading days). *(n = 116; official CBN/NBS data, not a sample)*

### Indicative: report with the caveat

- Most collected posts are not about money: 51% of YouTube posts are, 38% of Reddit's, 35% of TikTok's. *(n = 12,099; leans on rule labels (money vs not money 78%))*
- Most money talk has no clear feeling (neutral: TikTok 87%, YouTube 77%, Reddit 65%). Reddit is the angriest (13% angry). *(n = 4,760; leans on rule labels (mood agreement 77%))*
- Each platform's money talk leans a different way: investing leads YouTube (46%, still 43% without its 3 busiest threads); japa leads Reddit (40%, still 35% without its 3 busiest threads). *(n = 4,271; leans on rule labels (theme agreement 69%))*
- Promoters make up between 5.3% and 8.1% of money posts; ordinary people 77%, creators 17%. Promoters are most common on TikTok (up to 11% of its posts). *(n = 4,271; leans on rule labels (voice agreement 88%))*
- Comments on scams, dollars and politics are about twice as likely to reach 5+ likes (31–35%) as the average comment (15%); land and investing comments least (6%, 13%). TikTok and YouTube only. Total likes are not used: one comment holds 71% of all politics likes. *(n = 352; leans on rule labels (theme agreement 69%))*
- Scam warnings far outnumber scam promises: 178 posts warn (ponzi, scam, CBEX), 13 make promises. *(n = 191; modest n (191))*
- People quote rates far more than full sums: 77 of 109 money claims state a rate; only 5 give amount, interest and period together. *(n = 109; modest n (109))*
- Rates people quote have a median of 19% a year (middle half 15–25%), against 17% advertised (5 products) and headline inflation of 14.1%. 78% of quoted rates are above inflation. *(n = 77; modest n (77))*
- Beliefs are rarely spelled out: the most repeated ('Dollars are the safe place for savings', 'Saving in naira makes you poorer') appear in 8 posts each. *(n = 32; modest n (32))*

### Weak: a sketch at most

- Reddit comments are the most liked: 23% have 10 or more likes, against 10% on TikTok and 8% on YouTube. *(n = 2,788; Reddit counts upvote score, TikTok and YouTube count likes: not comparable)*
- Of 109 money claims, 43 are questions ('which fund pays 30%?'), 12 say what someone got. *(n = 109; claim type was wrong for 30% of checked claims)*
- TikTok's apparent lead, spending (26%), rests on a few videos: its 3 busiest hold 38% of it. Without them worries leads (21%). *(n = 45; driven by a few videos or threads)*

## Charts

- `charts/beat1a_p8_01_ada_options.png`
- `charts/beat2a_p7_06_themes_by_channel.png`
- `charts/beat2b_p7_13_platform_profile.png`
- `charts/beat3a_p7_04_worries_ranked.png`
- `charts/beat3b_p7_07_mood_by_channel.png`
- `charts/beat3c_p7_09_app_mentions.png`
- `charts/beat3d_p7_02_food_talk_vs_food_inflation.png`
- `charts/beat3e_p7_05_beliefs.png`
- `charts/beat4a_p7_01_dollar_talk_vs_naira.png`
- `charts/beat5a_p7_03_rates_users_vs_advertised.png`
- `charts/beat6a_p7_08_who_is_advising.png`
- `charts/beat6b_p7_10_likes_by_theme.png`
- `charts/beat7a_p7_11_what_we_collected.png`
- `charts/beat7b_p7_12_credits_by_platform.png`
