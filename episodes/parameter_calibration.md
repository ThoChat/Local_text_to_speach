---
title: Calibrating the two-level pedestrian model
speakers:
  ALEX: {voice: af_heart}
  SAM: {voice: am_michael}
---
<!--
Source: bottleneck_transversal_motion_analysis/Simulations/outputs/parameter_calibration/report.md
(calibration run of 2026-11-26) and its figures validation.png, profiles.png, grid_chi2_*.png.
Every number below comes from that report.
-->

# Intro
SAM: Today: how do you tune a crowd model so its simulated crowd sways like a real one? And how do you read the results? No notebook needed.

# What has to match
SAM: What exactly has to match?

ALEX: Both simulation and experiment are analysed the same way, in a three by three metre area in front of the door.
The first quantity is the main frequency of the sway. Add up everyone's sideways velocity times their mass: that's the sideways momentum of the crowd, and its strongest rhythm is the main frequency. Without obstacle, the experiment gives 0.138 hertz: one full sway, there and back, about every seven seconds.

SAM: And the second?

ALEX: The size of the swings. Every time the crowd's average sideways velocity changes sign, the crowd turns around, and the distance between two turns is one swing. The report uses the 90th percentile, called swing P-ninety: 90 percent of swings are smaller. It describes the big swings without hinging on a single extreme one.

SAM: So which targets go into the fit?

ALEX: Three. Without obstacle, the frequency, and swing P-ninety, about 0.58 metres. With the 60 centimetre gap, only swing P-ninety, and only one way: the simulation is penalised for swinging more than the experiment's 0.15 metres, never for swinging less.
The frequency isn't fitted with the cylinder, because the cylinder breaks up the sway: there, the main frequency jumps around from about 0.07 to 0.56 hertz. That's noise, not a rhythm.
And the 50 and 70 centimetre gaps stay out of the fit entirely. They are hold-out conditions, a check the fit never saw.

# Scoring a fit
SAM: How do you score a parameter set?

ALEX: First, randomness. Each simulation starts from random positions and speeds, fixed by a number called the seed. So each set is run with several seeds and averaged. During the search, every set uses the same four seeds, so differences come from the parameters, not from luck.
Then uncertainty. The experiment has only six or seven runs per condition, so each target has a standard error, and so does the simulation's average. Together they give one uncertainty, sigma.
For each target, the z-score is simulation minus experiment, divided by sigma: by how many standard errors the simulation misses. Between minus one and plus one is a good match. Beyond three is a clear disagreement. Negative means too low.

SAM: And the three z-scores become one number?

ALEX: Chi squared: the sum of the squared z-scores, where the 60 centimetre term only counts when positive. Lower is better. If every target is within one standard error, chi squared is at most three. Four means, for instance, one target missed by two standard errors.

# The search
SAM: Three parameters, wide ranges. How do you search?

ALEX: Three stages, for each mode. Stage one is a grid: eight to ten values per parameter, every combination, 800 sets per mode, each on two conditions and four seeds. It maps the whole range.
Stage two is an optimiser, differential evolution. It starts from the best grid points and breeds new candidates in between them: 546 sets per mode over 25 generations.

SAM: And stage three?

ALEX: That's the important one. With only four seeds, some sets score well just because their runs got lucky, and both the grid and the optimiser are drawn to exactly those sets.
So the optimiser's best set and the ten best grid points are run again with twenty new seeds, at all four conditions. That gives a fair chi squared, and the set with the lowest one is chosen.

[pause 0.8]

SAM: Did the luck matter?

ALEX: A lot. The optimiser's best fixed-mode set scored 0.35 on its own seeds, and 5.8 on fresh ones. For ten of the twenty-two candidates, chi squared more than doubled.

# The results
SAM: So, what came out?

ALEX: Goal-dependent mode: damping 0.554, balancing 0.316, maximum unbalancing 1.5 per second. Chi squared 3.45. The frequency is within the uncertainty. The swings are a bit small without obstacle, and a bit large at 60 centimetres.
Fixed mode: damping 0.1, balancing 0.316, maximum unbalancing 0.5. Chi squared 4.56. The frequency and the 60 centimetre swings match, but without obstacle the swings are only 0.31 metres, two standard errors too small.

SAM: So goal-dependent wins?

ALEX: Not clearly. Sets within 3.53 of the best chi squared count as equally good: for three parameters, that's the usual 68 percent confidence region. The two modes differ by about 1.1, so the data don't decide between them.
Also, in fixed mode, two parameters sit on the lower edge of the searched range, so the true best might lie beyond it.

# Reading the report
SAM: If someone opens the report, where should they look?

ALEX: First, the candidate tables. There are two chi squared columns, fit seeds and fresh seeds. Compare candidates only by the fresh seeds column. The gap between the two shows how lucky a set was.
Second, the profile plot. For each value of one parameter, it shows the best chi squared reachable by choosing the other two freely. A deep, narrow dip means the parameter is well determined. A curve that stays under its dotted line everywhere means it isn't.

SAM: And what does it show?

ALEX: The balancing rate is the best determined: both chosen sets use 0.316, and in goal-dependent mode the good fits sit between 0.3 and 0.6. The damping rate barely matters. On the grid maps, that's the light band of good fits running straight across the damping axis.

SAM: And the validation figure?

ALEX: Four panels, one quantity each, conditions along the bottom. Black dots with error bars are the experiment, blue squares the fixed mode, orange diamonds the goal-dependent mode. Only points on a grey background were fitted; the rest are checks. A coloured symbol inside the black error bar agrees with the experiment.
In the frequency panel, for example, the simulation stays around 0.13 to 0.14 hertz at every gap, while the experiment rises to about 0.28 at 70 centimetres.

# Limits
SAM: What doesn't work yet?

ALEX: Three things. First, the cylinder cuts the big swings by almost four in the experiment, but only by about two in the model. So the two swing targets pull against each other, and any fit is a compromise.
Second, at the 50 centimetre hold-out gap, both chosen sets swing too much, by about four standard errors.
Third, the simulated area holds 32 to 38 people, against 46 to 55 in the experiment, and none of the fitted parameters controls density.

# Recap
SAM: Let's recap.

ALEX: Three targets from the real crowd. A chi squared that weighs every miss by its uncertainty. A grid, an optimiser, then a fair check on fresh seeds. Balancing near 0.3 per second is well determined; the rest much less. And the model's cylinder damps the sway too weakly, which limits any fit.

SAM: Thanks for listening.
