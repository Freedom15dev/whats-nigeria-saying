# Story numbers, written by code

Every number the README uses, by beat. Rebuilt by `python -m src.story`.



---

## 1. The saver

**Ada, 27, earns about ₦250,000 a month in Lagos and wants to protect ₦50,000 of it each month. Where does the internet tell her to put it, and what would each option do?**

![The saver](charts/beat1a_p8_01_ada_options.png)

- ₦600,000 paid in over a year needs to grow to ₦644,777 just to keep up with 14.1% inflation (2026-10).
- Options that keep up: Kuda Fixed Savings (up to), Treasury bills (CBN average), Stanbic IBTC money market fund (past return), ARM money market fund (past return), PiggyVest SafeLock (up to), PalmPay CashBox (up to, news report).
- Options that fall behind: Cash at home, Bank savings account (CBN average), Bank 12-month deposit (CBN average).

> **Under the hood.** Ada is an illustration, not a real person, and no quotes are invented. Rates are CBN averages and what apps showed on 1 Dec 2026 ('up to' figures and past fund returns); they change, and tax is not counted. Not advice.

---

## 2. What people are doing

**When Nigerians talk about money online, what are they talking about?**

![What people are doing](charts/beat2a_p7_06_themes_by_channel.png)

- Each platform's money talk leans a different way: investing leads YouTube (46%, still 43% without its 3 busiest threads); japa leads Reddit (40%, still 35% without its 3 busiest threads).
- TikTok's apparent lead, spending (26%), rests on a few videos: its 3 busiest hold 38% of it. Without them worries leads (21%).
- Most collected posts are not about money: 51% of YouTube posts are, 38% of Reddit's, 35% of TikTok's.

More charts: [platform profile](charts/beat2b_p7_13_platform_profile.png)

> **Under the hood.** Themes come from keyword rules that agree with hand labels 69% of the time (96 posts never used to build them). Search words and platform ranking shape what was collected: this is not a survey (traps 1-3).

---

## 3. What they fear

**What money pressures do people name, and how do they feel?**

![What they fear](charts/beat3a_p7_04_worries_ranked.png)

- Of the money pressures people name, the naira and the dollar come up most (2.7% of posts a month on average), then food prices (2.0%) and rent and housing (1.7%). School fees barely appear (0.1%).
- Most money talk has no clear feeling (neutral: TikTok 87%, YouTube 77%, Reddit 65%). Reddit is the angriest (13% angry).
- Few app mentions take a side: of 340 mentions, 37 praise, 23 complain, 12 ask whether an app is safe.

More charts: [mood by channel](charts/beat3b_p7_07_mood_by_channel.png) · [app mentions](charts/beat3c_p7_09_app_mentions.png) · [food talk vs food inflation](charts/beat3d_p7_02_food_talk_vs_food_inflation.png) · [beliefs](charts/beat3e_p7_05_beliefs.png)

> **Under the hood.** Worries are keyword counts, and a mention is not always a complaint. Mood rules agree with hand labels 77% of the time; auto-captions misread Pidgin, and negation can flip meaning (trap 6).

---

## 4. The talk and the rate

**Did dollar talk follow the naira?**

![The talk and the rate](charts/beat4a_p7_01_dollar_talk_vs_naira.png)

- Dollar talk peaked in September (4.8% of posts); the official naira was strongest in September (₦1,327 per dollar). Other months: 1.6–2.5%. Robustness: without its single busiest thread, September is still 3.3% (still the highest month).
- The official rate went from ₦1,366 in June to ₦1,327 in September, then back to ₦1,350 in November (9 trading days).
- If Ada had put ₦50,000 a month into dollars from June to November at the official rate, her ₦300,000 would have bought $222.07, worth ₦299,742 at November's rate; in a 12-month deposit at 10.5% it would be about ₦308,896.

> **Under the hood.** The official CBN rate, not the street rate (trap 9). Timing lines up; that does not show cause (trap 10). YouTube dates are known to the month only (trap 4).

---

## 5. What people say they got

**Do the returns people quote beat inflation, and match what apps advertise?**

![What people say they got](charts/beat5a_p7_03_rates_users_vs_advertised.png)

- Rates people quote have a median of 19% a year (middle half 15–25%), against 17% advertised (5 products) and headline inflation of 14.1%. 78% of quoted rates are above inflation.
- People quote rates far more than full sums: 77 of 109 money claims state a rate; only 5 give amount, interest and period together.

> **Under the hood.** Users say; nobody's account was checked and no app is judged. In a hand check of 50 claims, 46% had a field wrong and 16% a wrong number or were not money claims at all (trap 8).

---

## 6. Who is advising Ada

**Who is giving the money advice, and how much of it is selling or scams?**

![Who is advising Ada](charts/beat6a_p7_08_who_is_advising.png)

- Promoters make up between 5.3% and 8.1% of money posts; ordinary people 77%, creators 17%. Promoters are most common on TikTok (up to 11% of its posts).
- Scam warnings far outnumber scam promises: 178 posts warn (ponzi, scam, CBEX), 13 make promises.
- Comments on scams, dollars and politics are about twice as likely to reach 5+ likes (31–35%) as the average comment (15%); land and investing comments least (6%, 13%). TikTok and YouTube only. Total likes are not used: one comment holds 71% of all politics likes.

More charts: [likes by theme](charts/beat6b_p7_10_likes_by_theme.png)

> **Under the hood.** Voice rules agree with hand labels 88% of the time. Promoters are a range because the pattern is a guess, not proof; bots and paid praise inflate praise (trap 7).

---

## 7. The honest limits

**Who is missing, what did the tools misread, and what can't we know?**

![The honest limits](charts/beat7a_p7_11_what_we_collected.png)

- 12,099 posts after cleaning; 91.9% are comments and replies.
- The 904 credits on the three platforms bought 12,099 clean posts: 23 per credit on TikTok, 16 on Reddit, 6 on YouTube.
- Pidgin is 5.2% of posts and 'other language' 3.3% (a floor: the rules miss some Pidgin; Yoruba, Hausa and Igbo are out of scope).
- The topic, feeling and speaker of all 12,099 posts were labelled by keyword rules (word lists in English and Pidgin), not by people. On 96 posts read one by one, which the rules were never tuned on, the rules picked the same main topic 69% of the time, against a target of 80%. So the theme shares in this story are approximate. The rules matched the feeling 77% of the time and the kind of speaker 88%.

More charts: [credits by platform](charts/beat7b_p7_12_credits_by_platform.png)

> **Under the hood.** Online talk leans young, urban and connected; people offline, older and rural voices are missing (trap 1). X returned nothing and was dropped; Facebook was out of scope. The posts read one by one to check the rules, and the 50 money claims checked by hand, were drafted with an AI assistant following the project's codebook and accepted by the author.


