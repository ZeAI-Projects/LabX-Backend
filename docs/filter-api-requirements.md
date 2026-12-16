# Filter API requirements

The user confirmed these four modules cover the LabX filter panels.
`GET /api/v1/filter` is implemented using [the unified OpenAPI contract](<../openapi (3).yaml>)
and ER 1.13. See [implementation mappings and limits](filters.md).
Screenshots establish visible controls and labels; they do not establish database
state transitions or access rules.
The user also confirmed that end-date calendars behave the same as start-date
calendars; separate end-date screenshots are unnecessary.

## Roadmap

Source: four user-supplied screenshots from 2026-12-15, named
`Screenshot 2026-12-15 085532.png`, `085544.png`, `085551.png`, and `085557.png`.
The list appears to correspond to `/roadmaps/my`; the module/tab title is outside
the supplied crops.

### Visible controls

| Control | Observed behavior | API responsibility |
| --- | --- | --- |
| Search | Separate search field above the filter panel | Listing query; no option list |
| Start date | Calendar input, displayed as `dd-mm-yyyy`; clear-date action | Listing query; no option list |
| End date | Date input, displayed as `dd-mm-yyyy` | Listing query; no option list |
| Status | Dropdown, initially `All statuses` | `data.my_roadmap_status` |
| Domain | Scrollable dropdown, initially `All domains` | `data.domains` |
| Clear / Apply | Panel actions | Frontend selection and query submission |

The status dropdown shows these labels in order:

1. Assessment Pending
2. Roadmap Ready
3. Roadmap Inprogress
4. Roadmap Completed
5. Abandoned

`All statuses` and `All domains` represent no restriction. The existing contract
assigns all/clear choices to the interface, so these are not stored options.

The visible domain names include Agriculture & FoodTech, AgriTech, AI & Technology,
Civic Technology, Clean Energy, and Climate & Sustainability. The screenshot does
not show the entire list. Domain options should come from eligible database
records rather than copying this partial list into code.

### Contract and schema work to resolve

- `/roadmaps/my` currently declares search, status, domain, page, and page size,
  but no start/end date parameters. Date filtering belongs to that listing API;
  `/filter` supplies dropdown choices. The visible `CREATED AT` column suggests
  creation-date filtering, but the screenshot alone does not confirm this rule.
- The start-date calendar visually disables dates after December 15, 2026.
  Confirm date bounds, timezone, and inclusive range semantics before implementing
  listing date validation. The user confirmed matching start/end picker behavior.
- The contract supports multiple statuses/domains using pipe-delimited parameters.
  These screenshots do not establish whether the UI supports multiple selections.
- ER 1.13 and the current `Roadmap` model have no per-roadmap lifecycle status.
  The five labels are now known, but persistence/derivation, transitions, and
  backfilling existing roadmaps still need a defined rule. The account-level
  `assessment_completed` flag alone cannot distinguish the five states.
- Do not create a new domain table: `domains` already exists. A status dropdown
  alone does not require a separate table; choose status storage when the
  lifecycle requirements are established.
- Joined-member and sent-request filters are absent from the confirmed set of
  four screens. Retain their contract fields with ER-backed membership choices
  and an empty sent-request list; no new request workflow is implied.

## Leaderboard

Source: four user-supplied screenshots from 2026-12-15, named
`Screenshot 2026-12-15 085616.png`, `085741.png`, `085747.png`, and `085805.png`.

### Visible controls

| Control | Observed behavior | API responsibility |
| --- | --- | --- |
| Search founders | Separate search field above the filter panel | Existing leaderboard `search` query; no option list |
| Domain | Multiple selection, showing `0/15 domains selected` | `data.leaderboard.domains`; send selected UUIDs as repeated `domain` parameters |
| Stage | Single choice, initially `All stages` | `data.leaderboard.stages`; send the selected stage name |
| Level | Single choice, initially `All levels` | `data.leaderboard.levels`; send the selected numeric level |
| Clear / Apply | Panel actions | Frontend selection and query submission |

Stage labels, in order: Discover, Validate, Build, Launch, Grow.
The level dropdown shows Level 1, Level 2, Level 3, Level 4, and Level 5 while
`All stages` is selected. This does not establish a permanent maximum of five
levels or demonstrate how the options change after selecting a stage.

The domain screenshot shows Healthcare & MedTech, Women Safety & Social Impact,
Cybersecurity, Smart Cities & Infrastructure, Education, and Finance & FinTech.
The remaining options are outside the crop. The displayed total of 15 is an
observed option count, not a hardcoded API count or selection limit.

### Contract and schema alignment

- The stage labels, multiple domain selection, and numeric level selection match
  the existing leaderboard query model and contract.
- `All stages`, `All levels`, and zero selected domains omit the corresponding
  listing filters. With no explicit domain selection, Global scope includes all
  domains and Domain scope uses the caller's eligible domains, per the contract.
- Filter domain choices now return the complete active catalog, independently of
  user and assessment, following the updated Filter requirement. Without explicit
  domain IDs, both Filter scopes derive levels from that catalog. The separate
  leaderboard listing retains its assessed-domain policy.
- The contract requires distinct ascending levels represented in the ranking
  scope and selected stage. The original `/filter` declares no `stage`
  query parameter. The implementation and aligned contract
  now include an optional stage parameter to receive that selection.
- The existing `domains`, `stages`, `levels`, `roadmaps`, and `level_progress`
  data sources support these controls; the screenshots introduce no need for
  another leaderboard filter table.
- Global/Domain and LabX/LabX Pulse selectors are outside these crops. Their
  existing contract definitions remain the baseline.

## Events

Source: ten user-supplied screenshots from 2026-12-15, named
`Screenshot 2026-12-15 085916.png`, `085924.png`, `085930.png`, `085936.png`,
`085942.png`, `085949.png`, `085955.png`, `090001.png`, `090009.png`, and
`090015.png`.

### Visible controls and options

| Control | Visible choices or behavior | Filter response field |
| --- | --- | --- |
| Category | Hackathon, Workshop, Webinar, Training, Incubator, Accelerator; Residency partly visible at the bottom | `data.events.categories` |
| Format | Online, In person, Hybrid | `data.events.formats` |
| Sort by | Soonest first (default), Latest first | `data.events.sort_options` |
| Location | Bengaluru, Chennai | `data.events.locations` |
| Start date / End date | Calendar inputs displayed as `dd-mm-yyyy`; start calendar has a Clear date action | No option list; event listing date filters |
| Eligibility | Eligible for my role | `data.events.eligibility` |
| Fee | Free, Paid | `data.events.fee` |
| Prizes & benefits | With prizes or benefits | `data.events.prizes_and_benefits` |
| Sponsorship | Sponsored only, Not sponsored | `data.events.sponsorship` |
| Search events | Separate search input above the panel | No option list; event listing search |
| Clear / Apply | Panel actions | Frontend selection and request submission |

The dropdowns show single selected choices. Unrestricted defaults are
`All categories`, `All formats`, `All cities`, `All eligibility`, `Any fee`,
`Any benefits`, and `All listings`. These are interface-owned choices and should
not be returned as stored options. Sorting is different: Soonest first is an
actual sort choice and remains the default.

The category dropdown is cut off at Residency; its remaining contents have not
been supplied. The two observed cities describe this screen's current options,
not an exhaustive permanent city catalog.

### Contract and schema alignment

- The original `EventsEventFilters.sort_by` allows only `soonest_first`. The new
  screenshot establishes Latest first as a second choice. The aligned contract
  includes `latest_first` and `data.events.sort_options`. The old note saying
  only Soonest first was visible is
  superseded by these screenshots.
- Category and format catalogs already exist in ER 1.13 as `event_categories`
  and `event_formats`. Read their active records; do not seed a partial catalog
  from these screenshots.
- For the older deployed schema, explicit `FILTER_EVENT_SCHEMA=legacy` compatibility
  reads categories and locations from visible event records and supplies the three
  confirmed format choices from configuration. This avoids changing the shared
  database. Empty event data yields empty category/location lists.
- ER 1.13 has `events.venue` but no structured event city field. The displayed
  city-only options would need a separate schema decision. The implementation
  returns exact visible published event venue values as location options.
  It does not assume a free-text venue is a city or infer one by parsing its name.
- Eligible for my role is a caller-relative filter, not a dropdown of account
  roles. The existing eligibility enum can support matching `ALL` or the
  authenticated account's role. Resolve that role server-side and keep this
  filter separate from event visibility and registration authorization.
- Free/Paid map to the existing `fee_type` values. With prizes or benefits maps
  to `has_prizes OR has_benefits`, not a requirement that both be true.
  Sponsored only / Not sponsored map to `is_sponsored` true / false.
- The original `/filter` example's eligibility label Founders and benefits label
  Prizes did not match the supplied UI labels. The examples and option values
  now use caller-relative eligibility and the combined benefits choice.
- Search, sort, selected filters, and dates are applied by the existing contract's
  `POST /events` listing operation. `/filter` supplies selectable options.
- The start-date calendar visually disables dates after December 15, 2026,
  although upcoming events are visible behind the panel. Do not infer a backend
  ban on future event filter dates from this screenshot. The user confirmed that
  end-date picker behavior matches the start-date picker. Date bounds and timezone
  still need a listing-level rule; this options endpoint returns no calendar dates.

## Achievements

Source: the three user-supplied Achievements filter screenshots in the final batch.

| Control | Choices in screen order | Filter response field |
| --- | --- | --- |
| Achievement category | Consistency, Events, General, Missions, Roadmap, Social Interaction | `data.achievements.categories` |
| Sort achievements | Highest progress, Name A to Z, Recently earned, Name Z to A | `data.achievements.sort_options` |
| Search achievements | Separate text input above the panel | Listing search; no option list |
| Clear / Apply | Panel actions | Frontend selection and request submission |

All categories is an interface-owned unrestricted choice. Highest progress is
the default sort. The four sort values are `highest_progress`, `name_asc`,
`recently_earned`, and `name_desc`, matching the original Achievements contract.
The screenshot shows an Unearned badge outside the panel; the contract's Earned
and Unearned status choices are retained in `data.achievements.statuses`.

The complete category and sort labels are now confirmed and are fixed option
definitions. No additional catalog table is needed to return them. This does
not invent achievement-category or progress persistence beyond ER 1.13; those
record-level concerns belong to the separate Achievements listing implementation.
