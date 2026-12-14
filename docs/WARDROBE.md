# Wardrobe: how STUMF writes clothing, hair, tattoos and saved outfits

Code: `xboxlab/save/wardrobe.py`. Data: `xboxlab/data/wardrobe.json.gz` (5,145 wardrobe items with their slots and
names, 772 parlour tattoos, the barbers' styles and colours, the game's hair kits and 227 ready outfits).

## Rows (each character's own inventory, section `0xd3f59a5e`)
- Everything sits under the character's `wardrobe` container (`slotid_wardrobe`).
- **Clothing, accessories, the game's own piercings:** one wardrobe-list row (list 4: the six usual columns plus
  WearStatusHashes, 0 when not worn), Quantities 1, not equipped.
- **Make-up, nail polish, toenails, grillz, other piercings, hair, tattoos:** one main-list row.
- **Phone case, tint, wallpaper, ringtone:** one main-list row under `phone_mod_container`.
- **Barber slots:** exactly one row each at hairstyle `0x68146fbf`, hair colour `0xc428c925` (Jason also beard
  `0x1eeeb258`, beard colour `0x104ddb0a`, chest hair `0xda736954`). More than one sticks the barber.
- **Tattoos:** one row each at `slotid_tattoo`, in the order bought; only the last one has EquippedFlags true.
- A garment an unlock list holds at 0 is hidden in the wardrobe; STUMF sets owned ones to 15, as the game does.

## Looks (PlayerAppearance, section `0x9653b39d`)
- Jason's entry then Lucia's, 31 records each. A record lists kits `{KitName, StateName}` (BASE `0x44e21c90` for most).
- The base look `0x3db5f65a` (and `0x13cbed55`, `0x2750d0b2`, `0xa714bf1a` where they have kits) carry the hair,
  beard and tattoos. A barber change swaps the kit in every look that has hair. A new tattoo's kit goes at the end of
  each look that follows the tattoos; the base look always.
- 11 records are saved-outfit slots. The game lists 10 and never shows `0xa1205245`, so STUMF never writes there. An
  outfit a player saves is named "Outfit" (`0xcbe62f7c`). A name with no garments is a leftover and counts as free.
  The slot a character is wearing is never rewritten.

## Rules STUMF keeps
- A tattoo's row and kit are written and removed together.
- A story hairstyle is worn as kits only; Lucia's barber hairstyle row comes out, since a row left beside a story
  style brings the old hair back. "Repair looks" fixes that and extra rows at a barber slot.
- Items never seen in a game-written save, and going past 4,095 items, need Experimental on.
- An outfit only holds pieces the character can wear: their catalogue garments (added to the wardrobe first), pieces
  of their own ready outfits, or things they already own. At most 60 pieces.
- Outfit share codes: `STUMF-OUT1-…` (character, name and kits, with a checksum).

## Not done
- Play as another character (Vicki, Mandy and others), and a 3D wardrobe preview.
- Nothing here has been confirmed on a console yet: every write is checked against the synthetic test saves only.
