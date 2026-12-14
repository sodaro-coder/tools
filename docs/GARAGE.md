# Garage: how STUMF writes cars, garages and properties

Everything here is in Lucia's inventory (inventory 0 of section `0xd3f59a5e`), even Jason's cars, plus the vehicle
records in section `0x7e56d644`. Code: `xboxlab/save/garage.py` and `xboxlab/save/records.py`. Data:
`xboxlab/data/garage.json`.

## Rows
- **Property:** a main-list row at `slotid_property` under `property_storage` (impound lots: `property_storage_impound`).
  Under it each garage container (`slotid_garage_container`, or `slotid_garage_container_ambient` for a safehouse's
  parking) and under each container its `garage_0N` at `slotid_garage`. `garage_0N` has N spots
  (`slotid_vehicle_0..N-1`). The rows use consecutive GUIDs at the offsets every game-written save shows.
  Owning one also sets its unlock state (15; stockyard 14) and `propertiesowned` +1 when the game counts it.
- **Car:** one vehicles-list row (19 columns) under the garage row at its spot. STUMF writes: ParkingSpots = the spot,
  a fresh SerialNumber, SaveKey = its record id, VehicleBitSets 32, Properties = the property, OriginalPresets = a
  standout's preset, and 0 / true where the game writes them. Under it: the five base wear rows for four-wheeled road
  cars and the trunk (`vehicle_trunk_storage_<2|4|6|10>` at `slotid_trunk`), not equipped.
- **Record:** `{id, version 1, crc32, bytes}`. The garage form (a parked car) is the parts (tag 1) and the plate (tag 7).
  A car out in the world has tags 2-9 too: damage (2, 3, 4, 8, 9), fuel (5) and dirt (6).

## Rules STUMF keeps
- A car is only added with a record it can build (stock parts, a standout or police look, a copy, a share code). A car
  without a record spawns without wheels, so that's refused.
- Never a tracker: `advanced_tracker` / `integrated_tracker` words and their rows are left out, and can be taken out.
- One part per mod slot; a shop part also gets its item row under the car.
- Plates: A-Z and 0-9, up to 3 each side of the state emblem or one block of 7-8. Setting a plate drops the
  plate-text part words.
- At most 40 vehicles; the item registry keeps headroom below 4095.
- Edition cars go in `vehicle_storage_exclusive` in the form the game writes before delivery (no record), so the game
  delivers them.
- Condition (repair, refuel, clean) only exists on a car's street-form record; a parked car has none.

## Not confirmed on a console yet
Everything is synthetic-tested. Experimental (off until you tick it): safehouse parking spots, models the game wasn't
seen parking, paint finishes, the car editor, condition, the GTA+ Elegy.
