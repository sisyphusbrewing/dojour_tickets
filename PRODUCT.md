# Product

<!-- impeccable:product-schema 1 -->

<!-- Written Dec 9 2026 for the Impeccable design skill (.claude/skills/impeccable),
     from what Sam has already decided and said (CLAUDE.md and the project's
     standing rules), not from a new interview. Change a line here when Sam
     changes his mind. This repo is public: keep private business details out. -->

## Platform

web

## Users

- **Guests** buying comedy tickets and finding their way around on show night.
  Almost all on a phone, often first-timers in a new room.
- **Staff** (bartenders, door, managers) using the staff site on their own
  phones at the bar, mid-shift, in low light. A touch screen and a Stream Deck
  at the bar too.
- **Comics** and their teams, on pages with no login (advance, walk-on song,
  pay request, ticket reports).
- **Sam**, the owner. Not a programmer. Reads every page and email himself.

## Product Purpose

Sisyphus is a brewery and 90-seat comedy club in Minneapolis. The public
website (a Shopify store, sisyphusbrewing.com) sells tickets and says what is
on. This repo is everything around it: the staff site at
staff.sisyphusbrewing.com (schedule, time clock, door list, booking board,
supplies, gift cards), the guest and comic pages, and the printed and posted
things (posters, ads, signs, menus). Success is a guest who feels at home in a
new space quickly, and staff who can do the thing in two taps.

## Positioning

An independent club run by its owner: comedians get 100% of the door, and the
ticket fee pays the host and feature. The aim is the "Disney World of Comedy":
immersive, joyful, built around the guest's night from checkout to the first
beer.

## Operating Context

- Staff pages are opened on phones, one-handed, behind a bar. Check every
  change at phone width first, then desktop.
- Pages are plain static HTML, CSS and JavaScript served by GitHub Pages, with
  no build step and no framework. Shared styles: `staff.css`, `staff.js`, and
  the simpler look `staff/look.css` (new staff pages are built on it).
- The public site is a Shopify theme. The live theme is never edited: work on
  a duplicate and give Sam a preview link and the theme name to publish.
- Posters, ads and signs are made by scripts (Python, Pillow) and checked as
  rendered images at the sizes they ship at.

## Capabilities and Constraints

- Keep pages dependency-light and self-contained. No new framework or build
  tooling for a design change.
- Customer and comic pages have no staff top bar and no login.
- Words on a page are plain English. Official comic bios are used word for
  word.

## Brand Commitments

- **Name:** "Sisyphus" (the rebrand drops "Brewing"). Comedy club and brewery.
- **Colors**, from the official logo files: slate blue `#4A6C86`, charcoal
  `#393636`, gray `#918F90`, white `#FFFFFF`. These are the palette. A design
  pass does not replace them or add a new accent color without Sam.
- **Headings:** section headings use the tilted blue band from the logo, as on
  the website's Drink Menu page. The slant is a key brand element.
- **Logo:** the hop and barrel badge stays as it is. Logo and identity changes
  go slowly: show Sam the artwork on its own, large, and wait for his explicit
  final approval before it goes on a page, favicon, poster or email.
- **Ethos:** Camus's absurd hero. "Il faut imaginer Sisyphe heureux" (one must
  imagine Sisyphus happy). Used lightly, never preachy.
- **Feel:** Willy Wonka mixed with Sisyphus: wonder and play inside a plain,
  honest frame. A feel only, never Wonka's names or artwork.
- **Staff pages:** "simple and easy for people to read and use" (Sam, Nov 15
  2026): big plain text, plain headings, one box per list with thin lines
  between rows, one bright button per box.
- **Voice:** plain, conversational, dry and funny, warm underneath. No
  marketing hype, no buzzwords, no exclamation-point enthusiasm. Length fits
  the piece.

## Evidence on Hand

- Staff pages in this repo (`staff/`, `schedule/`, `clock/`, `booking/`, ...).
- A partial copy of the Shopify theme in `theme/` (reference, not the live
  site).
- Do not invent testimonials, press quotes, awards, ticket counts or
  "seats left" claims.

## Product Principles

1. The guest's comfort comes first: say what is happening now and what to do
   next.
2. Simple beats clever on anything staff use during a shift.
3. Automate the dull part, and put the fun in the object people see.
4. Honest numbers and honest words, always.
5. Sam sees and approves anything that changes the brand before it is live.
