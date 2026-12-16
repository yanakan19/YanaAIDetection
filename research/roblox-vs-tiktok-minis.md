# Roblox vs TikTok Minis for a new game dev business

Research date: 2026-12-16. Method: web search plus fetches of official docs. Items marked **[UNVERIFIED]** come only from third-party blogs or could not be confirmed. Items marked **[OFFICIAL]** were read on an official Roblox/TikTok page.

## 0. Correction to the brief

**"Premium Payouts" no longer exists as a named program.** Roblox's FY2025 10-K says the **Creator Rewards Program** launched July 2025 and replaced the legacy Engagement-Based Payouts (Premium Payouts) program. A third-party calculator dates the deprecation to 24 July 2025. Many 2026 blogs still describe Premium Payouts and a "Premium Playtime Score"; treat those as outdated.

---

## 1. Roblox

### 1.1 Account creation
1. Create a Roblox account (roblox.com), verify email, then open Creator Hub (https://create.roblox.com) and Roblox Studio.
2. **Age check for publishing (2026 rules, from Roblox DevForum announcements)**:
   - To publish a game that reaches users over 16 and Trusted Friends: complete an age check (facial age estimation or government ID) and have an account at least 2 days old.
   - Reaching all ages or the under-16 audience ("Kids/Select" tiers) is stricter. Third-party summaries cite: verification, 2-step verification, Plus/Premium or a refundable fee, a full content rating, and a threshold of "highly engaged, age-verified players" (500, reportedly cut to 250 in Aug 2026). **[UNVERIFIED, figures conflict between sources]**
   - A 19 Nov 2026 update says games with no age-restricted content can reach 16+ by answering one question instead of the full Maturity and Compliance Questionnaire.
   - From 26 Aug 2026, Creator Store publishing no longer accepts phone-only verification.
3. **Group/entity**: you can publish under a personal account or a Group. A company can own a Group; no business registration is required to publish. DevEx is paid to the individual or entity named on the tax form. **[Group ownership/payout-to-entity details not verified; check DevEx docs]**
4. **DevEx payout/tax [OFFICIAL]**: age 13+, Roblox-verified email, valid DevEx portal account, IRS W-9 (US) or W-8 (non-US) on file, legal name must match the request. After approval you have one week to submit payment method and tax form in the DevEx Portal or the request is declined and Robux refunded.
5. **Regions**: DevEx is not available in every country; I could not retrieve the official supported-country list. **[UNVERIFIED, check DevEx FAQ]**

### 1.2 Monetisation
| Source | Details | Status |
|---|---|---|
| **Creator Rewards: Daily Engagement** | 5 Robux/day when an Active Spender plays 10+ min and your game is one of their first 3 launched that day. Third parties define Active Spender as $9.99+ spend in last 60 days. | Rate from official page via search summary; Active Spender threshold **[UNVERIFIED]**; rate may change |
| **Creator Rewards: Audience Expansion** | ~35% of Robux spent by new/returning players in their first two months. | Official page via search summary; could not fetch page directly |
| **Hold** | Third parties say a 60-day hold on rewards before Robux are spendable/cashable. | **[UNVERIFIED]** |
| **Game passes, developer products, subscriptions, private servers** | Robux earned in-experience. Roblox's cut is widely reported as 30% (creator keeps ~70%). | **[UNVERIFIED]**: official passes/products pages not retrieved; official page confirms only that avatar-item splits differ (30/40/30 in-game) |
| **Creator Store (plugins/models)** | Min price $4.99 plugins / $2.99 models; 30-day escrow. | [OFFICIAL] |

**DevEx [OFFICIAL, https://create.roblox.com/docs/production/monetization/developer-exchange]**
- Minimum: 30,000 Earned Robux per cash-out; one completed request per calendar month.
- Standard rate: $0.0038/Earned Robux ($114 per 30,000), effective 5 Sep 2025.
- Higher rate: $0.0054 for Earned Robux from passes/products/subscriptions/private servers bought by **US players verified 18+**. (Third parties say effective 8 Jun 2026; not stated on the official page.)
- Legacy: Robux earned before 5 Sep 2025 cash out at $0.0035 and are used first.
- Processing: ~10 business days first time, ~5 after. Only Earned Robux count (not purchased).

**Realistic expectations**: most experiences earn near zero. A game needs sustained concurrent players and spenders. 30,000 Robux (~$114) is a low bar, but meaningful income needs a hit or a portfolio. I found no reliable official distribution data; treat blog "earnings" claims sceptically. **[UNVERIFIED]**

### 1.3 Game requirements
- Community Standards and Terms of Use; maturity/compliance questionnaire sets content ratings; age-gating as in 1.1.
- Moderation is largely automated plus human review; assets are scanned on upload. Common rejection/removal causes: copyright/IP copying, inappropriate content, off-platform links/chat, gambling-like mechanics (random-chance paid items need odds disclosure per Roblox policy **[policy details not re-verified]**), exploitative monetisation.
- Technical: experiences run on Roblox's engine (client/server); platform limits on memory, part counts and device targets (PC, mobile, console, VR).
- Publishing is self-serve (no pre-release approval queue), but the 2026 "publishing requirements/evaluation process" can restrict reach. See https://devforum.roblox.com/t/new-publishing-requirements-evaluation-process-for-games/4573166

### 1.4 How to build
- **Roblox Studio** (free), language **Luau**. Docs/tutorials: https://create.roblox.com/docs
- Setup: install Studio, create a place, script server/client logic, use DataStores for saving, MarketplaceService for passes/products.
- Test: Studio Play/Test with multiple clients, emulator for devices, then a private/friends-only release.
- Publish: File > Publish to Roblox, set audience/rating in Creator Hub, then make public.
- Cost: free tools; no upfront platform fee (a refundable fee/Premium may apply to reach all ages).

### 1.5 Discovery and growth
Discovery is algorithmic (recommendations, Home, search) driven by engagement and retention; plus Roblox ads (Sponsored), social/YouTube/TikTok promotion, groups, and updates/events. Creator Rewards explicitly pays for new-user acquisition. A huge existing audience (the FY2025 10-K is the source for company-level figures) but a very crowded market.

### 1.6 Costs, risks, fit
- Low barrier, low cost, huge audience, strong scripting community; solo-friendly.
- Risks: rule changes (Premium Payouts replaced; DevEx rate, age gating and publishing rules changed repeatedly in 2025-26), hit-driven outcomes, platform dependence, child-safety compliance burden, Robux locked into Roblox economy until DevEx.
- Income is lumpy; Robux are not a fiat-denominated contract.

---

## 2. TikTok Minis (Mini Games)

### 2.1 Account creation [OFFICIAL, developers.tiktok.com]
1. Create a **TikTok for Developers** account.
2. Developer Portal > My organizations > Create organization. Enter the **full legal business name** (public, cannot be changed). Invite members (Admin/Member).
3. **Business verification**: admin submits business documentation. Mandatory for monetisation and for release. Specific documents are on a separate "Verify Your Business" page (not retrieved).
4. **Industry Qualification Review**: verify the organization as a legitimate Mini Games publisher; if the game's owner differs from the verified business, you need registration documents for both plus an authorisation letter.
5. Manage apps > Connect an app, select org, name, type.
6. Submit and get approved the app's **basic information**.
- **Entity requirement: a registered business is effectively required.** A solo dev would need a company/sole-proprietor registration that TikTok accepts. **[Which entity types/countries qualify: not verified]**
- **Access**: search results quote docs saying TikTok Minis is "currently only available to approved partners". **[UNVERIFIED current gating; confirm in portal]**
- **Regions**: launched in US, Japan, Indonesia, Turkey, Saudi Arabia, Thailand, Brazil, Malaysia, Philippines, Vietnam. **US launch needs separate TikTok approval and protected-data eligibility**; Vietnam needs a G1 Online Game License. Developer-country eligibility not verified.
- Timeline: a blog claims 15-30 business days for entity verification. **[UNVERIFIED]**
- Payout/tax setup: not documented on the pages I could read. **[UNVERIFIED]**

### 2.2 Monetisation
- **In-app ads (IAA)**: rewarded/incentivised video and interstitials [OFFICIAL overview]. Built-in analytics for monetisation ROI and eCPM.
- **In-app purchases (IAP)**: virtual goods through TikTok payment; users pay in **Beans**; developer revenue counted on Beans consumed in your game; reference rate 100 Beans = $1, though user cost may be higher after taxes/channel fees (https://developers.tiktok.com/docs/en/in-app-purchases).
- **Revenue share: NOT FOUND.** No public percentage for TikTok (global) Minis. The 60% ads / 90% IAP figures seen in results refer to **Douyin** (China) and must not be applied here. Terms are presumably in the developer contract. **[UNVERIFIED]**
- Payout thresholds/schedule/DevEx equivalent: not found.
- Earnings expectations: only promotional third-party claims; none reliable.

### 2.3 App requirements [OFFICIAL, submit-your-app-for-review]
- Prerequisites: verified business, industry qualification, approved basic info, required capabilities integrated.
- **Code scan**: TikTok Login API must be implemented; no zero-byte files; restricted dynamic script sources; network requests only to domains declared in local config.
- Limits: ZIP max 200 MB; uncompressed 60 MB (Unity) / 30 MB (others); up to 30 preview versions; one production + one gray release; first launch must be production; production must stay online.
- App must be English-compatible. Content policy/age-rating specifics not retrieved.

### 2.4 How to build
- Engines: **Unity (WebGL)** and **Cocos** are officially supported; other H5/JS frameworks packaged as ZIP appear possible (not verified). Overview: https://developers.tiktok.com/docs/en/mini-games-overview ; guide: https://ads.tiktok.com/resources/help/article/how-to-develop-tiktok-mini-games
- Flow: build, ZIP as code asset, preview via QR code in a test user's TikTok, submit for review (manual or auto release), release (optionally gray release). Also: https://developers.tiktok.com/docs/en/minis-preparation-stage , https://developers.tiktok.com/docs/en/mini-game-analytics
- Starter templates/SDK downloads: not enumerated here; find in the portal.

### 2.5 Discovery
Games surface inside TikTok (feeds, creator videos, shares) - strong virality potential and a social/short-video fit; specifics of ranking not documented in what I read. Marketing via TikTok creators/ads is the natural lever.

### 2.6 Costs, risks, fit
- Upfront: company registration, verification delays, English localisation, Unity/Cocos competence; no known platform fee.
- Risks: gated/partner access, region limits, undisclosed revenue share, new and fast-changing product, lighter policy transparency, US regulatory uncertainty for TikTok. Poor fit for a solo hobbyist; plausible for a registered small studio making casual/hyper-casual games.

---

## 3. Side-by-side

| Dimension | Roblox | TikTok Minis |
|---|---|---|
| Access | Open, self-serve | Business verification + industry qualification; possibly approved partners only |
| Entity needed | No (individual OK) | Registered business, effectively yes |
| Identity | Age check (face/ID) for 16+ reach; tax form for DevEx | Business docs; legal rep ID reportedly [UNVERIFIED] |
| Money | Creator Rewards, passes/products/subs (~70% share [UNVERIFIED]) | Rewarded/interstitial ads, IAP via Beans |
| Revenue split | Partly verified | Not public |
| Cash out | DevEx $0.0038-0.0054/Robux, min 30k, monthly | Not found |
| Tech | Studio + Luau (free) | Unity WebGL / Cocos, ZIP <= 200MB |
| Review | Self-publish; automated moderation; reach gating | Manual review + code scan |
| Discovery | Roblox algorithm, huge catalogue | TikTok feed/virality |
| Time to first release | Days | Weeks (verification) |
| Platform risk | Rule churn | Gating, unknown terms, regional/political |

## 4. Recommendation
**Start with Roblox.** It has no entity gate, documented payouts, free tools, fast iteration, and a published DevEx rate. TikTok Minis has attractive virality but its revenue share, payout terms and access are not public, and it requires business verification. Run TikTok Minis as a low-cost parallel track: register the organization and apply early, since verification is slow, and build there only once terms are confirmed.

### First 90 days
- **Days 1-14**: Create Roblox account, complete age check, learn Luau/Studio tutorials, set up a Group; register a business if you plan one; open TikTok developer account and organization and start business verification; read DevEx and Creator Rewards docs; collect the exact supported-country lists.
- **Days 15-45**: Build and ship a small, replayable Roblox loop (session length 10+ min matters for Daily Engagement), with one game pass and one developer product; set age/maturity rating; private playtests.
- **Days 46-75**: Iterate on retention using Creator Hub analytics; add events/updates; short-form video marketing; test small ad spend. Prototype a TikTok Minis casual game in Unity/Cocos if approved.
- **Days 76-90**: Review metrics (D1/D7 retention, spender rate, Robux earned); decide: scale the Roblox game, begin a second title, or submit the Minis build. Complete DevEx tax setup early; account for the earned-Robux hold and 30,000 minimum.

## 5. Could not verify
- Official Creator Rewards page contents (fetch failed; relied on search summaries); Active Spender threshold; 60-day hold.
- Roblox 70/30 split for passes/products; DevEx country list; Group payouts.
- TikTok Minis: revenue share, payout schedule/threshold, tax setup, partner-only gating status, supported developer countries, content policy details, verification timeline.
- Third-party blogs are promotional and frequently outdated.

## Sources
- https://create.roblox.com/docs/production/monetization/developer-exchange
- https://create.roblox.com/rewards (search summary only)
- https://create.roblox.com/docs/production/monetization
- https://create.roblox.com/docs/marketplace/marketplace-fees-and-commissions
- https://devforum.roblox.com/t/creator-rewards-is-live/3838257
- https://devforum.roblox.com/t/new-publishing-requirements-evaluation-process-for-games/4573166
- https://devforum.roblox.com/t/a-simpler-path-to-publish-plus-invite-early-testers/4930524
- https://www.sec.gov/Archives/edgar/data/1315098/000131509826000024/rblx-20251231.htm
- https://developers.tiktok.com/docs/en/mini-games-overview
- https://developers.tiktok.com/docs/en/perpare-your-developer-account
- https://developers.tiktok.com/docs/en/submit-your-app-for-review
- https://developers.tiktok.com/docs/en/industry-qualification-review
- https://developers.tiktok.com/docs/en/in-app-purchases
- https://developers.tiktok.com/docs/en/minis-preparation-stage
- https://developers.tiktok.com/docs/en/mini-game-analytics
- https://ads.tiktok.com/resources/help/article/how-to-develop-tiktok-mini-games
- Third-party (low confidence): https://www.ipfoxy.com/blog/ideas-inspiration/5684 , https://bigspy.com/blog/maximizing-revenue-tiktok-minis-beans-payments , https://rolearn.dev/guidance/roblox-devex-requirements-2026/
