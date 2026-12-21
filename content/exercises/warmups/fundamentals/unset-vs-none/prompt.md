`update_profile` returns an updated copy of a profile.
Three cases must stay distinct:

- `update_profile(p)` leaves the nickname alone
- `update_profile(p, nickname='Al')` sets it
- `update_profile(p, nickname=None)` clears it, storing `None`

Right now clearing does nothing. Fix it.
