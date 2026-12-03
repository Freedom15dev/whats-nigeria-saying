# What's Nigeria Saying?
### The internet talks. We analyse.

**Investigation 01: Money, the Naira & Nigerians**

I read 12,099 public posts, comments and replies from TikTok, YouTube and Reddit, written between 29 May and 29 November 2026, to find out what Nigerians say about protecting their money. Then I set that talk against the official naira rate, inflation and the returns savings products actually advertise.

**Read the article: [I Went Through 12,099 Nigerian Conversations About Money](https://www.linkedin.com/pulse/i-went-through-12099-nigerian-conversations-money-heres-freedom-oboh-kinaf)** · [Findings pack](exports/findings_pack/) · [Notebooks](notebooks/) · [Methodology](#methodology) · [Data and ethics](#data-and-ethics) · [Reproduce it](#reproduce-it)

---

## Contents

- [The short version](#the-short-version)
- [Why this question](#why-this-question)
- [How I investigated](#how-i-investigated)
- [How I got the data: Scrape Atlas](#how-i-got-the-data-scrape-atlas)
- [1. Where should Ada put her money?](#1-where-should-ada-put-her-money)
- [2. What are Nigerians talking about?](#2-what-are-nigerians-talking-about)
- [3. What are they worried about?](#3-what-are-they-worried-about)
- [4. Did dollar talk follow the naira?](#4-did-dollar-talk-follow-the-naira)
- [5. Do the returns people quote beat inflation?](#5-do-the-returns-people-quote-beat-inflation)
- [6. Who is giving the advice?](#6-who-is-giving-the-advice)
- [7. What can I trust in this data?](#7-what-can-i-trust-in-this-data)
- [What I learned](#what-i-learned)
- [What to take away](#what-to-take-away)
- [Questions this raises](#questions-this-raises)
- [Methodology](#methodology)
- [Reproduce it](#reproduce-it)
- [Project structure](#project-structure)
- [Data and ethics](#data-and-ethics)
- [Sources and licence](#sources-and-licence)

---

## The short version

Online, the money worry Nigerians name most is **the naira and the dollar**. It ranks first or second among named money pressures in every month I studied.

But in those six months the official naira barely moved. It went from ₦1,366 per dollar in June to ₦1,350 in November, a change of about 1%, and the naira was slightly *stronger* at the end. Inflation, meanwhile, never fell below **14.1%**, and food inflation peaked at **20.3%** in July.

So the conversation was watching the exchange rate, while the steadier loss was happening to prices. For someone saving ₦50,000 a month, cash and the average bank account lost ground to inflation. Saving in dollars at the official rate went nowhere. Only options paying more than about 14% kept up, and every one I found pays 16% or more. But most of those are "up to" figures, past fund returns or claims nobody can check.

The rest of this report tests that story, and shows where it holds and where the data is too thin to say.

---

## Why this question

Nigerians make money decisions in an economy where prices, the exchange rate and the returns on savings all move at once, and where trust in banks and apps is part of the decision. A lot of the advice people get now comes from strangers online: creators, commenters, and people selling something.

That conversation leaves a record. I wanted to read it at scale and ask three things: what people say they are doing with their money, what they fear, and whether the picture they paint matches what the official numbers show.

**This is not a survey.** It is a sample of what people chose to say in public, on three platforms, found through my search words. It leans young, urban and online. The people I can't hear are a large part of Nigeria: everyone offline, most older and rural Nigerians, and conversations in Yoruba, Hausa and Igbo.

---

## How I investigated

| Step | What happened |
|---|---|
| **Platforms** | TikTok, YouTube and Reddit (r/Nigeria and r/investnaira). X was tested and returned nothing; Facebook was out of scope. |
| **Period** | 29 May to 29 November 2026, counted month by month. |
| **What I collected** | Videos and threads found by 27 search words in English and Pidgin, plus 10 Reddit searches. For the top 10 items per platform per month, I collected their comments and replies, and video transcripts. |
| **Cleaning** | 14,173 rows read → duplicates removed → rows outside the dates or without a Nigerian signal dropped → **12,099 posts**. Usernames replaced by codes, contact details removed. |
| **Labelling** | Every post given a **topic** (saving, dollars, investing, land or gold, spending, japa, worries, scams, trust and safety, politics, off-topic), a **mood** and a **voice** (who is speaking) by keyword rules in English and Pidgin. Tested on 96 posts labelled by an AI assistant from the codebook and reviewed by me: the rules agreed on the topic 69% of the time (target 80%), the mood 77% and the voice 88%. |
| **Money claims** | Amounts, rates and periods pulled out of comments ("730k at 20%, getting 4k a month"). Two rounds of 50 claims checked for reading errors, drafted by an AI assistant from the codebook and reviewed by me. |
| **Reality check** | Talk set against the CBN's official exchange rate, NBS inflation and the rates savings apps advertise. |

Most of what I collected is conversation, not content: **91.9% of the posts are comments and replies.** That is where people talk back.

---

## How I got the data: Scrape Atlas

None of this would be possible by hand. TikTok, YouTube and Reddit each make it hard to
collect public posts at scale, and each returns data in a different shape. I used
[Scrape Atlas](https://scrapeatlas.com), an API that collects public posts, comments and
transcripts from many platforms and returns them in one consistent format. I paid for
my own credits; this is not a sponsored project.

**How it works**

- **One request, one job.** You ask for something specific: "TikTok videos for this
  search word", "the comments on this video", "this video's transcript", "this Reddit
  thread with its replies". Each request returns the items plus a status that says
  whether the answer is complete or partial.
- **Credits, not subscriptions.** Each successful request costs credits: 1 for most
  requests here (a search page, a page of comments, a transcript), 2 for an X search.
  Failed requests cost nothing. Every response says how many credits it used and how
  many are left, so the budget can be tracked call by call.
- **Pages, not everything at once.** A response gives about 10 to 50 items and a
  bookmark (a "cursor") for the next page. I capped how many pages any video or thread
  could use.
- **Dates and regions.** Searches can be limited to a date window, which worked on
  TikTok and YouTube. The region setting is only a preference: a "Nigeria" search
  still brought back posts from India and the Philippines, so I filtered for Nigerian
  posts in my own code.

**What it gave this project**

| Platform | Credits | Clean posts | Posts per credit |
|---|---|---|---|
| TikTok | 283 | 6,576 | 23 |
| Reddit | 183 | 2,889 | 16 |
| YouTube | 438 | 2,634 | 6 |

YouTube cost the most per post, partly because it only gives dates like "3 months
ago", so 120 videos' exact dates had to be fetched one by one.

**Where it fell short**

- **X returned nothing,** even for a single word like "piggyvest", so X is not in
  this study.
- **Auto-captions misread Pidgin.** Transcripts come from the platforms' own
  captions; "don fall" (has fallen) came back as "don't fall". I fixed known errors
  before reading mood.
- **What you get is what the platform ranks.** Search results follow each platform's
  "top" or "relevance" order, not a random sample.

All 983 calls, with their cost and result, are in `docs/pull_log.csv`. Only one
file, `pipeline/client.py`, talks to the API. It enforces a per-run limit and a total
budget, makes one call at a time and retries once at most.

---

## 1. Where should Ada put her money?

*Ada is a hypothetical illustration, not a real person.* She is 27, lives in Lagos, earns about ₦250,000 a month and wants to protect ₦50,000 of it every month.

If she pays in ₦50,000 at the start of each month for a year, she puts in **₦600,000**. With inflation at **14.1%** (October 2026), that money needs to grow to about **₦644,777** just to buy what it would have bought when she saved it.

![Bar chart of what a year adds to ₦600,000 saved at nine rates. Cash, the average bank savings account and the average 12-month deposit fall short of the ₦44,777 needed to keep up with inflation; Kuda, Treasury bills, two money market funds, PiggyVest and PalmPay rates clear it.](exports/findings_pack/charts/beat1a_p8_01_ada_options.png)

Three options fall behind:

- **Cash at home** stays at ₦600,000.
- **The average bank savings account** (5.36%, CBN, September 2026) reaches about ₦617,281.
- **The average 12-month bank deposit** (10.5%) reaches about ₦633,605.

Six options clear the line, but they are not the same kind of number:

| Option | Rate a year | What the rate is |
|---|---|---|
| Kuda Fixed Savings | 16% | "up to", advertised on its website |
| Treasury bills | 16.24% | CBN average, September 2026 |
| Stanbic IBTC money market fund | 16.57% | a past return this year, reported in the news |
| ARM money market fund | 17.24% | a past return in 2026, from the fund's factsheet |
| PiggyVest SafeLock | 19.5% | "up to", advertised on its website |
| PalmPay | 20% | "up to" across its savings products, from a news report |

An advertised "up to" rate is a ceiling, with conditions. A past fund return is history, not a promise. A CBN average is what the market paid. None of them is guaranteed, and none of these sums counts tax.

**What this tells us.** At inflation of 14.1%, the line between keeping up and falling behind sits around 14% a year. Cash and the average bank account sit well below it. That is the quiet loss the rest of this report keeps coming back to.

**What this doesn't tell us.** Which option is right for Ada. That depends on risk, how soon she needs the money, tax and fees, which none of this measures. This is an illustration, not advice.

> **Under the hood.** Each month's ₦50,000 grows month by month at the yearly rate shown; the "keep up" line runs the same sum at the inflation rate. App rates were read from each company's website, a fund factsheet or a news report on 1 December 2026 (`data/manual/app_rates.csv`). OPay, Cowrywise and the big banks published no rate I could read, so they are not on the chart.

---

## 2. What are Nigerians talking about?

Before asking what people fear, it helps to know what they talk about at all. The first surprise is how little of the collected conversation is about money: only **51%** of YouTube posts, **38%** of Reddit posts and **35%** of TikTok posts. The rest is praise for creators, jokes, emoji and other subjects that sit under money videos.

Among the posts that are about money, each platform leans a different way.

![Three bar charts of money topics by platform. Investing leads YouTube at 46%, japa leads Reddit at 40%, and spending appears to lead TikTok at 26%.](exports/findings_pack/charts/beat2a_p7_06_themes_by_channel.png)

- **YouTube is where people learn to invest.** Investing is **46%** of its money posts: money market funds, stocks, Treasury bills, the Dangote IPO.
- **Reddit is where people talk about leaving.** Japa (moving abroad, or moving back) is **40%** of its money posts.
- **TikTok looks like a marketplace, but that picture is fragile.** Spending appears to lead at **26%**, but three busy seller-ad videos hold **38%** of it. Take those three out and **worries** lead TikTok instead, at **21%**.

I ran the same test on every platform: drop the three busiest videos or threads and see if the leader survives. YouTube's investing lead does (**43%** without them). So does Reddit's japa lead (**35%**). TikTok's spending lead does not.

![Six small charts comparing the platforms: share of posts about money, dollar mentions, Pidgin, money claims, possible promoters and comments with 10 or more likes.](exports/findings_pack/charts/beat2b_p7_13_platform_profile.png)

**What this tells us.** There is no single "Nigerian money conversation" online. YouTube gives you the investor's version, Reddit the emigrant's, and TikTok the shopper's and the worrier's. Anyone listening to one platform hears one slice.

**What this doesn't tell us.** What each platform's whole audience thinks. I collected what my search words found and what each platform ranked highest. Topic labels also come from keyword rules that agree with the reviewed test labels about 69% of the time (see [finding 7](#7-what-can-i-trust-in-this-data)), so treat these shares as approximate.

---

## 3. What are they worried about?

A topic appearing in a post does not mean the writer is worried about it. So I kept two measures apart: **what money pressures people name** (keyword counts), and **how they sound** (mood labels).

![Bar chart of money pressures named in posts: the naira and the dollar 2.6%, food prices 2.1%, rent and housing 1.5%, then can't save, fuel, electricity, pay and jobs, school fees and losing money to an app.](exports/findings_pack/charts/beat3a_p7_04_worries_ranked.png)

Across the six months, the naira and the dollar come up most: **2.7%** of posts in an average month. Next come **food prices** (2.0%) and **rent and housing** (1.7%). **School fees barely appear (0.1%).** The chart counts all six months together, which gives busier months more weight, so its figures differ slightly (2.6%, 2.1% and 1.5%); the order is the same.

These shares are small because most posts are not about pressures at all. The ranking is the point: the naira and the dollar rank first or second every month.

Then the mood. Most money talk has **no clear feeling** in it: neutral is **87%** on TikTok, **77%** on YouTube and **65%** on Reddit. Where feeling does show, Reddit is the angriest, at **13%** angry, and about half of those angry posts are about politics.

![Mood of money posts by platform: mostly neutral; TikTok leans humour, YouTube leans hopeful, Reddit leans angry.](exports/findings_pack/charts/beat3b_p7_07_mood_by_channel.png)

People rarely take a side about the apps they name. Of **340** mentions of an app or bank, **37** praise it, **23** complain and **12** ask whether it is safe. The rest just mention it.

More charts: [app mentions by stance](exports/findings_pack/charts/beat3c_p7_09_app_mentions.png) · [food talk against food inflation](exports/findings_pack/charts/beat3d_p7_02_food_talk_vs_food_inflation.png) · [beliefs people state](exports/findings_pack/charts/beat3e_p7_05_beliefs.png)

**What this tells us.** The exchange rate and food prices are the pressures people name first. Most of the talk is matter-of-fact rather than emotional, and anger concentrates on Reddit.

**What this doesn't tell us.** How much any of this hurts. A mention of rent might be a complaint, a question or an ad. Beliefs are hardest of all: the most repeated ones ("dollars are the safe place for savings", "saving in naira makes you poorer") appear in only **8 posts each**, too few to rank.

---

## 4. Did dollar talk follow the naira?

If the naira is the top worry, does the conversation move when the rate moves?

![Two panels on one time axis. Top: dollar talk as a share of posts, flat near 2% except a peak of 4.8% in September. Bottom: the official naira rate, from ₦1,366 in June down to ₦1,327 in September and back to ₦1,350 in November.](exports/findings_pack/charts/beat4a_p7_01_dollar_talk_vs_naira.png)

Dollar talk sat between **1.6% and 2.5%** of posts in every other month, then jumped to **4.8%** in September. September is also when the official naira was strongest: **₦1,327** per dollar, down from **₦1,366** in June. By November it was back at **₦1,350** (averaged over the 9 trading days published so far).

A single busy thread could produce a spike like that, so I removed September's busiest one. Dollar talk was still **3.3%**, still the highest month.

So the timing lines up: people talked most about the dollar in the month the naira moved most. Notably, the move was the naira getting *stronger*, which is not what a worry about the dollar usually expects. And one month is one data point.

What did the rate's path mean for a saver? Suppose Ada had turned ₦50,000 a month into dollars from June to November at the official rate. Her **₦300,000** would have bought **$222.07**, worth **₦299,742** at November's rate: slightly less than she put in. The same money in a 12-month deposit at the CBN average of 10.5% would be about **₦308,896**.

**What this tells us.** In this window, dollar talk and the rate moved at the same time. And over these six months, saving in dollars protected nothing: the naira ended about where it started.

**What this doesn't tell us.** That one caused the other, or that it will hold in another period. The rate here is the **official** CBN rate. What people actually pay at a bureau de change or through an app (the street, or parallel, rate) is not in this data and can differ. The dollar test also ignores fees, and covers six months of a currency that has moved far more in other years.

---

## 5. Do the returns people quote beat inflation?

When people mention a return in a comment, what do they say it is?

![Dot plot of 77 rates users state, with a median of 19%, against five advertised rates with a median of 17% and lines for inflation at 14.1%, food inflation 19.1%, Treasury bills 16.2%, the bank 12-month deposit 10.5% and the savings deposit 5.4%.](exports/findings_pack/charts/beat5a_p7_03_rates_users_vs_advertised.png)

The rates people quote have a **median of 19%** a year, and the middle half sit between **15% and 25%**. That is above the **17%** median of the five products I could find advertised rates for, and above headline inflation of **14.1%**. **78%** of quoted rates are higher than inflation.

On paper, then, the online conversation is full of returns that beat inflation. Look closer and that confidence thins out:

- Of **109** money claims, **77** mention a rate, but only **5** give the amount, the interest and the period together: enough to check that the sum works.
- Many quoted rates are questions or hopes ("which fund pays 30%?"), not money anyone received.
- In a check of 50 claims (drafted by an AI assistant from the codebook and reviewed by me), **46%** had at least one field read wrong. Most of those errors were in the type of claim; **16%** had a wrong number or were not money claims at all.

There are four different things here, and they are easy to confuse:

| | Meaning |
|---|---|
| **A rate in a comment** | what someone typed: a memory, a hope, a question or an ad |
| **An advertised rate** | what an app says, often "up to", with conditions |
| **A past return** | what a fund paid before; not a promise |
| **A realised return** | what a person actually earned, after tax and fees |

This data holds the first three. It never holds the fourth.

**What this tells us.** The rates circulating online run higher than what is advertised, and well above what banks pay on average. Inflation-beating returns are the norm in the conversation. Whether they are the norm in people's accounts, I cannot say.

**What this doesn't tell us.** That anyone earned these returns. Every claim is self-reported. Nobody's account was checked, and no app is judged.

---

## 6. Who is giving the advice?

![Bar chart of who speaks in money posts: ordinary people 76.8%, creators 17.0%, promoters between 5.3% and 8.1%, news 0.8%.](exports/findings_pack/charts/beat6a_p7_08_who_is_advising.png)

Most money talk comes from **ordinary people (77%)**, not creators (**17%**) or news pages (under 1%).

**Promoters** (people selling a product, plan or paid advice, or pushing an app in the comments) make up between **5.3% and 8.1%** of money posts. It is a range because spotting a promoter is a guess from patterns. The low end counts selling words. The high end adds phone numbers, WhatsApp and "DM me" invitations, and texts posted word for word more than once. Promoters are most common on **TikTok**, up to **11%** of its posts.

The crowd is warier than the scams. **178** posts warn about scams ("ponzi", "scam", the collapse of CBEX), against **13** that make the kind of promise scams make ("double your money", "pays daily").

What gets attention is a different matter. On TikTok and YouTube, comments about **scams, the dollar and politics** are about twice as likely to reach 5 or more likes (**31–35%**) as the average comment (**15%**). Comments about **land (6%)** and **investing (13%)** rarely do.

I measured it this way on purpose. Counting total likes was misleading: one comment holds **71%** of all the likes on politics comments, so totals measure a viral moment, not a topic.

More charts: [likes by topic](exports/findings_pack/charts/beat6b_p7_10_likes_by_theme.png)

**What this tells us.** Peer advice dominates, the selling is a minority, and warnings outnumber scam promises more than ten to one. But the posts that win attention are about scams, the dollar and politics, not the slower subjects of investing and land.

**What this doesn't tell us.** Who is trustworthy. A "promoter" label is a pattern, not a verdict on any person or business, and nobody in this data is accused of anything. Likes measure attention, not accuracy.

---

## 7. What can I trust in this data?

This is the section to read before quoting any number above.

![Stacked bars of posts collected by platform and kind: TikTok 6,576, Reddit 2,889, YouTube 2,634, mostly comments and replies.](exports/findings_pack/charts/beat7a_p7_11_what_we_collected.png)

**Who is missing.** The posts lean young, urban and connected. People offline, most older and rural Nigerians, and anyone writing in Yoruba, Hausa or Igbo are outside this sample. Pidgin is **5.2%** of posts and other languages **3.3%**. The Pidgin figure is a floor, because the rules miss some of it.

**What shaped the sample.** My 27 search words decided what I found. Each platform's own ranking ("top", "relevance") decided which videos and threads I read most closely: the top 10 per platform per month. This is not a random sample, and 91.9% of it is comments and replies under those items.

**How good the labels are.** Every post's topic, mood and voice came from keyword rules, not from people. To test them, an AI assistant labelled 96 posts from the codebook, posts the rules had never been tuned on, and I reviewed those labels. Then I compared:

| | Rules agreed with the reviewed labels |
|---|---|
| Topic | **69%** (target: 80%) |
| Mood | **77%** |
| Voice (who is speaking) | **88%** |

The topic rules **missed the 80% target**. I kept them rather than pay for a model-based labeller, so every topic share in this report is approximate. The rules are better at telling money talk from everything else (they agreed **78%** of the time on that) than at choosing between money topics.

**What "checked" means for money claims.** The claim checks (drafted by an AI assistant from the codebook and reviewed by me) test whether the numbers were read correctly from the text. Nobody checked, or could check, any claim against anyone's bank or investment account.

**What it cost.** Collection used **904** Scrape Atlas credits across the three platforms. TikTok gave **23** clean posts per credit and Reddit **16**. YouTube gave only **6**, partly because each video's exact date had to be fetched one by one (120 of its 438 credits).

![Credits by platform and purpose: TikTok 283, YouTube 438, Reddit 183.](exports/findings_pack/charts/beat7b_p7_12_credits_by_platform.png)

---

## What I learned

### 1. The conversation watched the exchange rate; prices did the damage

The naira and the dollar are the pressures people name most, and dollar talk peaked when the rate moved. But over these six months the official naira ended about 1% stronger, while inflation stayed at 14% and above and food inflation near 20%. For a saver, the real risk in this period was inflation eating low-yield savings: cash and the average bank account fell behind, and dollars at the official rate went nowhere.

*Implication:* in a period like this one, attention to the exchange rate can crowd out attention to the rate a saver's money actually earns.

### 2. Online, high returns are common; checkable returns are rare

The median rate people quote is 19%, above what apps advertise and well above bank averages. But only 5 of 109 claims give the full sum, and many quoted rates are questions or hopes.

*Implication:* the online conversation makes inflation-beating returns sound routine. The evidence that people are earning them is thin.

### 3. Each platform tells a different money story

YouTube is about investing, Reddit about leaving the country. TikTok's apparent spending lead rests on three seller-ad videos, and without them worries lead. These leads (except TikTok's) survive removing the busiest threads.

*Implication:* any claim about "what Nigerians say online" depends on which platform you listened to.

### 4. Advice comes from peers; attention goes to alarm

Ordinary people do most of the talking, promoters are a minority (5.3–8.1%), and scam warnings vastly outnumber scam promises. Yet the comments most likely to be liked are about scams, the dollar and politics, not investing or land.

*Implication:* what spreads is not the same as what informs.

---

## What to take away

### For everyday savers

- **Measure a return against inflation, not against zero.** At 14.1% inflation, ₦600,000 saved over a year needs to reach about ₦644,777 just to stand still. Cash and the average bank account didn't ([finding 1](#1-where-should-ada-put-her-money)).
- **Ask what kind of number a rate is.** "Up to" is a ceiling with conditions; a fund's past return is history; a rate in a comment is a claim ([finding 5](#5-do-the-returns-people-quote-beat-inflation)).
- **Ask for the whole sum.** A claim you can check states the amount, the interest and the period. Only 5 of 109 claims did.
- **Treat "pays daily" and "double your money" as warnings.** The crowd already does: 178 posts warned for every 13 that made such promises ([finding 6](#6-who-is-giving-the-advice)).

### For people sharing money advice online

- **Say whether a rate is advertised, past or guaranteed**, and give the amount, period and whether tax was taken. Only 5 of the 109 claims I found gave enough to check the sum.
- **Say when you are selling.** Between 5.3% and 8.1% of money posts look like promotion; readers can't tell which unless the author says so.

### For savings apps and fintechs

- **Publish the conditions next to the headline rate, with a date.** Several of the rate pages I read on 1 December 2026 gave an "up to" rate with no date, and some gave no rate at all (details in [Sources and licence](#sources-and-licence)).
- **Answer the safety question in plain words.** When people take a side on an app, almost half the time they are asking whether their money is safe (12 of 72) or complaining (23 of 72).

### For researchers and policymakers

- **Social listening can add timing, not totals.** Dollar talk moved in the same month as the rate, which suggests online talk can show *when* something is on people's minds. It cannot show how many people, or which people.
- **Listen across platforms and languages, and check the labels.** Each platform gave a different story, and my topic rules reached 69% agreement, not 80%. Any similar study needs several platforms, Nigerian-language coverage and a hand-checked test set.

---

## Questions this raises

- Are people actually moving their savings into the options they discuss, or only talking about them?
- Do people who quote 20–30% returns know whether those rates are ceilings, past returns or promises?
- Would the naira lead the worries in a year when it fell sharply, and would inflation then get more attention, or less?
- Do the same pressures (food, rent, the exchange rate) lead among older and rural Nigerians who are not online?
- What does this conversation sound like in Yoruba, Hausa and Igbo?
- Would the same patterns appear in the next six months, or were they specific to a period when the naira held steady?

---

## Methodology

<details>
<summary><b>Data collection</b></summary>

- **Source:** public posts, comments and transcripts collected through the Scrape Atlas API. Only public content; no private accounts, messages or logins.
- **Platforms:** TikTok and YouTube (video search, comments, transcripts) and Reddit (r/Nigeria and r/investnaira threads with their comments). X was tested on 30 November 2026 and returned nothing; Facebook was out of scope.
- **Search words:** 27 for videos, grouped by question (dollars and the rate, saving and apps, investing, land and gold, worries, japa, scams and trust), in English and Pidgin (`config/search_words.yaml`). Reddit used 10 money words inside r/Nigeria plus whole-subreddit listings. Some TikTok searches were refused by the platform and reworded; some were anchored with a Nigerian word because TikTok's Nigeria setting lets other countries in.
- **Depth:** the top 10 items per platform per month (by views for videos; by money words in the title, then comments, for Reddit threads), with up to 3 pages of comments each, and transcripts of the top videos.
- **Dates:** YouTube gives dates like "3 months ago", so 120 videos' exact publish dates were fetched one by one.
- **Limits:** every call went through one client with a per-run cap and a project budget, and is recorded in `docs/pull_log.csv` (video and thread IDs only). 904 credits were used on the three platforms.

</details>

<details>
<summary><b>Data cleaning</b></summary>

- 14,173 rows read from the raw files; duplicates removed on platform and post ID (13,437 left).
- 126 rows dropped for dates: outside 29 May to 29 November 2026, or YouTube videos dated only "about 6 months ago" (13 of 15 such videos I checked were from before 29 May).
- 1,212 rows dropped with no Nigerian signal in the post or its parent video or thread (the naira, a Nigerian place, bank or app, Pidgin, or a Nigerian subreddit).
- **12,099 posts kept.** Each comment keeps a link to its video or thread.
- A selection rule once matched "japa" inside "Japan"; the 17 off-topic videos it let in were replaced.
- Usernames replaced by salted SHA-256 codes; mentions of other accounts, phone numbers and emails removed from the text.
- Known auto-caption mistakes in Pidgin ("don fall" heard as "don't fall") fixed before mood was read.
- Language flagged as English, Pidgin or other by marker words.

</details>

<details>
<summary><b>Classification: topic, mood and voice</b></summary>

- **Topics:** saving, dollars, investing, land or gold, spending, japa, worries, scams, trust and safety, politics, off-topic. One main topic per post.
- **Moods:** worried, angry, hopeful, resigned, neutral, humour.
- **Voices:** creator, ordinary person, promoter, news.
- **Rules:** keyword and phrase lists per label, in English and Pidgin (`config/codebook.yaml`). A hopeful word after a negation ("not safe") counts as worried. A Reddit thread's topic comes from its title. A comment with no topic words of its own is off-topic unless it is a buyer's question under an ad ("location?"), which takes the ad's topic.
- **Testing:** the rules were written from 50 agreed posts, adjusted on 150 more, then scored once on a fresh 96 drawn afterwards, labelled by an AI assistant from the codebook and reviewed by me: topic 69%, mood 77%, voice 88%. One idea, giving every comment its thread's topic, scored worse (66–67%) and was dropped.

</details>

<details>
<summary><b>Money claims</b></summary>

- Amounts ("730k", "₦4,000", "#6million"), rates ("20%", "per annum") and periods ("a month", "daily") pulled from comments, replies and Reddit posts.
- An **implied rate** (the yearly return a post's own numbers add up to) is computed only when the amount, the interest and the period are all stated. For example, 730k earning 4k a month is about 6.6% a year, tested in `tests/test_claims.py`.
- Two rounds of 50 checks, drafted by an AI assistant from the codebook and reviewed by me. The first parser was wrong on 72% of claims (it read income as interest), so it was rewritten; the second round, on 50 new claims, found 46% with a field wrong and 16% with a wrong number.

</details>

<details>
<summary><b>Economic comparison</b></summary>

- **Exchange rate:** the CBN's official central rate, averaged over each month's trading days. November 2026 covers 9 trading days.
- **Inflation:** year-on-year headline and food inflation from the NBS, published by the CBN, to October 2026.
- **Bank and Treasury rates:** CBN averages for savings deposits, 12-month deposits and Treasury bills, to September 2026.
- These series are reused from (+234) Money Matters ([live app](https://money-matters-ng.streamlit.app/) · [code](https://github.com/Freedom15dev/nigeria-money-dashboard)) with its own cleaning code, and match its published panel for every month it covers (`data/economy/SOURCES.md`).
- **Ada's sums:** ₦50,000 paid in at the start of each month for 12 months, earning interest monthly at the yearly rate; "keeping up" is the same sum at the latest inflation rate. No tax or fees.
- **The dollar test:** each month's ₦50,000 converted at that month's official average rate, valued at November's rate.

</details>

<details>
<summary><b>Robustness checks</b></summary>

- **Busiest-thread test:** each platform's leading topic and the September dollar peak were recomputed without the busiest threads or videos. YouTube's and Reddit's leads held; TikTok's did not; the September peak held.
- **Viral-comment test:** total likes were dropped as a measure after one comment proved to hold 71% of all likes on politics comments; the share of comments with 5 or more likes is used instead.
- **Comparable measures only:** Reddit counts upvote score, not likes, so it is left out of every likes comparison.
- **Promoters as a range:** a low and a high estimate, never a single number.
- **Every finding is rated** solid, indicative or weak by its sample size and what it depends on (`exports/findings_pack/findings_ranked.csv`).

</details>

---

## Reproduce it

Collection is finished. Everything after it rebuilds from the raw files without calling any API.

```
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env       # SCRAPEATLAS_API_KEY (collection only) and AUTHOR_SALT: a long random string,
                             # e.g. py -c "import secrets; print(secrets.token_hex(32))"

python pipeline/run_all.py --dry-run          # lists the collection calls and their cost; makes none
python pipeline/run_all.py --build            # cleaning, labels, claims, comparison, findings pack, validation
python -m src.story                           # rebuilds the findings pack on its own
python notebooks/build_notebooks.py           # re-runs the eight walk-through notebooks
pytest
python pipeline/validate.py --publish-check   # what may be committed to this public repo
```

Python 3.15 on Windows, through the `py` launcher; dependencies are pinned in `requirements.txt`.

**Raw files are not in this repo** (they hold usernames). To rebuild from scratch, put your own Scrape Atlas key in `.env` and run the collection phases: dry-run first, then `--live`, one platform at a time, for example `python pipeline/run_all.py --phase 2 --channel tiktok --live`. This project used 904 credits. Platforms change what they return, so your numbers will differ a little. With raw files in `data/raw/`, `--build` alone rebuilds everything.

**Outputs:** tables in `data/processed/`, charts in `exports/`, and the public set of charts, ranked findings and numbers in `exports/findings_pack/`.

---

## Project structure

```
config/                  search words, codebook, Pidgin fixes, app names, settings
pipeline/
  client.py              the only code that calls Scrape Atlas: budgets, one retry, pull log
  collect_*.py           TikTok, YouTube and Reddit collection
  clean.py  label.py     cleaning; topic, mood and voice rules
  claims.py              money claims and app mentions
  economy.py  compare.py the economy data; talk against the economy
  explore.py  platforms.py  findings.py   deeper analysis; findings rated by strength
  validate.py            checks every row, and what may be published
  run_all.py             --dry-run, --live, --build
src/
  chart_style.py         house chart style
  story.py               the findings pack
notebooks/               01_foundations to 08_story, one walk-through per phase
docs/pull_log.csv        every API call, its cost and result
data/economy/            official rate, inflation and bank rates, with SOURCES.md
data/manual/             advertised app rates, each with a source and date
data/processed/          aggregate tables only
exports/findings_pack/   every chart (PNG + CSV), findings_ranked.csv, numbers.json, glossary, under the hood
tests/                   pytest
```

---

## Data and ethics

- **Public posts only.** Nothing private was collected, and no account was logged into.
- **No one can be traced from this repo.** Usernames never leave the author's laptop; posts, comments and the labelled samples stay private, because full comment text can be pasted into a search box and found. What is published is counts, shares and rates (`.gitignore` and `pipeline/validate.py --publish-check` enforce this).
- **Political talk is counted, never quoted.**
- **Not a survey.** These posts do not represent all Nigerians, and the report never claims they do.
- **Claims are claims.** No money claim was checked against any bank or investment account, and no app or bank is judged.
- **Labels are imperfect,** and the report says how imperfect, where it matters.
- **Coverage is uneven:** three platforms, two languages, and each platform gives different data.
- **Timing is not cause.** When talk and the economy move together, this report describes it and stops there.

---

## Sources and licence

- **Posts:** public posts, comments and transcripts from TikTok, YouTube and Reddit, 29 May to 29 November 2026, collected through Scrape Atlas.
- **Economy:** Central Bank of Nigeria (official exchange rate, money market rates) and NBS inflation published by the CBN, reused from (+234) Money Matters ([live app](https://money-matters-ng.streamlit.app/) · [code](https://github.com/Freedom15dev/nigeria-money-dashboard)). API addresses and pull dates are in `data/economy/SOURCES.md`.
- **App rates:** PiggyVest and Kuda from their own websites, where the "up to" rates showed no date; ARM from its fund factsheet; PalmPay and Stanbic IBTC from news reports. OPay's OWealth page gave no rate, Cowrywise's pages showed no money market fund rate, and GTBank's fixed-deposit page showed no rate. All seen on 1 December 2026; sources in `data/manual/app_rates.csv`.
- **Built with** the help of an AI coding assistant (Claude).

The Scrape Atlas credits were paid for by the author. This is not a sponsored project.

Code: [MIT licence](LICENSE). Data keeps each source's own terms.

Freedom Oboh · data analyst, Lagos · numbers as of 1 December 2026

---

This is a learning project using public posts and public data. It is not a survey, and it is not investment or financial advice.
