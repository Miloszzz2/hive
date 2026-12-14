# Games worth reading

Losses and draws involving an MCTS bot, rules finishes first.
A ring is occupied hexes next to that queen. A blank ring means she
is still in hand. 'Walked off' means the player to move lowered the
opponent's ring after it had already reached 3.

## ladder-0.1-1:4

White: mcts-0.1s. Black: mcts-1s.
Result: BlackWins (rules), 74 plies, score for mcts-0.1s = 0.
Final rings: white 6, black 3.

Walked off a ring:
- ply 53 White `wS1 bS2\`: Black's queen ring 4 -> 3
- ply 59 White `wS1 bS2\`: Black's queen ring 4 -> 3
- ply 60 Black `bB1 wQ`: White's queen ring 5 -> 4
- ply 65 White `wS1 bS2\`: Black's queen ring 4 -> 3
- ply 66 Black `bB1 wQ`: White's queen ring 5 -> 4

```
  1 White wB1  W=- B=-
  2 Black bG1 wB1/  W=- B=-
  3 White wB2 wB1\  W=- B=-
  4 Black bA1 bG1/  W=- B=-
  5 White wA1 -wB1  W=- B=-
  6 Black bA2 bA1\  W=- B=-
  7 White wQ wB2-  W=1 B=-
  8 Black bQ \bA1  W=1 B=1
  9 White wA1 \bQ  W=1 B=2
 10 Black bA2 wQ\  W=2 B=2
 11 White wA2 wA1/  W=2 B=2
 12 Black bB1 bA2-  W=2 B=2
 13 White wA2 -bQ  W=2 B=3
 14 Black bB1 wQ-  W=3 B=3
 15 White wA3 wA1/  W=3 B=3
 16 Black bA3 bB1/  W=3 B=3
 17 White wA3 wA1-  W=3 B=4
 18 Black bA3 -bA2  W=4 B=4
 19 White wG1 /wA2  W=4 B=4
 20 Black bS1 bB1-  W=4 B=4
 21 White wG2 wA3-  W=4 B=4
 22 Black bG2 bA1-  W=4 B=4
 23 White wG2 -wA1  W=4 B=4
 24 Black bS2 /bG2  W=4 B=4
 25 White wG2 -bA1  W=4 B=5
 26 Black bG2 /bS2  W=5 B=5
 27 White wB2 -bA3  W=4 B=5
 28 Black bA1 -wA2  W=4 B=4
 29 White wS1 wA1/  W=4 B=4
 30 Black bQ wA3\  W=4 B=1
 31 White wS1 bQ-  W=4 B=2
 32 Black bS1 bS2\  W=5 B=2
 33 White wG1 /bQ  W=5 B=3
 34 Black bG3 bB1-  W=5 B=3
 35 White wA1 bG3\  W=5 B=3
 36 Black bB2 \bA1  W=5 B=3
 37 White wS2 wA1\  W=5 B=3
 38 Black bB2 bA1  W=5 B=3
 39 White wG3 wS1\  W=5 B=3
 40 Black bB2 wA2  W=5 B=3
 41 White wB1 \wB2  W=5 B=3
 42 Black bS2 wG3-  W=5 B=3
 43 White wA3 -wG3  W=5 B=3
 44 Black bB2 bA1/  W=5 B=3
 45 White wB1 -bG2  W=5 B=3
 46 Black bB2 wA2/  W=5 B=3
 47 White wS2 bG3/  W=5 B=3
 48 Black bA1 /wA1  W=5 B=3
 49 White wS2 wA1\  W=5 B=3
 50 Black bS2 /wG3  W=5 B=3
 51 White wG3 bQ/  W=5 B=4
 52 Black bG1 wG3/  W=5 B=4
 53 White wS1 bS2\  W=5 B=3
 54 Black bA1 wS2-  W=5 B=3
 55 White wS1 wG3\  W=5 B=4
 56 Black bB2 \wA2  W=5 B=4
 57 White wB1 \wB2  W=5 B=4
 58 Black bA1 /wS2  W=5 B=4
 59 White wS1 bS2\  W=5 B=3
 60 Black bB1 wQ  W=4 B=3
 61 White wB1 -bG2  W=4 B=3
 62 Black bB1 -bG3  W=5 B=3
 63 White wS1 wG3\  W=5 B=4
 64 Black bB2 wA2/  W=5 B=4
 65 White wS1 bS2\  W=5 B=3
 66 Black bB1 wQ  W=4 B=3
 67 White wB1 \wB2  W=4 B=3
 68 Black bB1 bG2  W=4 B=3
 69 White wB1 -bB1  W=4 B=3
 70 Black bB1 wQ  W=4 B=3
 71 White wB1 /wG1  W=4 B=3
 72 Black bA1 -bB1  W=5 B=3
 73 White wB1 wG1  W=5 B=3
 74 Black bB1 -bG3  W=6 B=3
```

## ladder-0.5-1:2

White: mcts-0.5s. Black: mcts-1s.
Result: BlackWins (rules), 70 plies, score for mcts-0.5s = 0.
Final rings: white 6, black 5.

Walked off a ring:
- ply 22 Black `bB2 wQ`: White's queen ring 4 -> 3
- ply 40 Black `bB2 wQ`: White's queen ring 5 -> 4
- ply 47 White `wG1 bA2-`: Black's queen ring 4 -> 3
- ply 52 Black `bB2 wQ`: White's queen ring 5 -> 4
- ply 57 White `wA2 /bG2`: Black's queen ring 5 -> 4
- ply 61 White `wA1 /bG1`: Black's queen ring 5 -> 4
- ply 65 White `wA2 -wB1`: Black's queen ring 4 -> 3

```
  1 White wB1  W=- B=-
  2 Black bB1 /wB1  W=- B=-
  3 White wG1 wB1/  W=- B=-
  4 Black bA1 bB1\  W=- B=-
  5 White wS1 -wG1  W=- B=-
  6 Black bQ bA1-  W=- B=1
  7 White wQ wG1-  W=1 B=1
  8 Black bA2 /bA1  W=1 B=1
  9 White wB2 -wS1  W=1 B=1
 10 Black bA3 -bB1  W=1 B=1
 11 White wB2 \wS1  W=1 B=1
 12 Black bA3 wQ\  W=2 B=1
 13 White wG2 wB2-  W=2 B=1
 14 Black bS1 bA3-  W=2 B=1
 15 White wA1 -wB2  W=2 B=1
 16 Black bA2 wQ/  W=3 B=1
 17 White wA1 /bQ  W=3 B=2
 18 Black bB2 bS1/  W=3 B=2
 19 White wA2 -wS1  W=3 B=2
 20 Black bB2 bA2\  W=4 B=2
 21 White wA2 bQ-  W=4 B=3
 22 Black bB2 wQ  W=3 B=3
 23 White wS2 wA2\  W=3 B=3
 24 Black bS2 bA2\  W=4 B=3
 25 White wB2 wG2  W=4 B=3
 26 Black bB2 bS2  W=4 B=3
 27 White wS1 wB2/  W=4 B=3
 28 Black bS1 wS2-  W=4 B=3
 29 White wG3 /wA1  W=4 B=3
 30 Black bA3 /wQ  W=4 B=3
 31 White wB2 -wG1  W=4 B=3
 32 Black bB2 wQ  W=4 B=3
 33 White wG1 bA3\  W=3 B=4
 34 Black bA1 /bS2  W=4 B=3
 35 White wS1 bA2/  W=4 B=3
 36 Black bB2 -wQ  W=5 B=3
 37 White wA3 wG3\  W=5 B=3
 38 Black bG1 /bB1  W=5 B=3
 39 White wA3 -bG1  W=5 B=3
 40 Black bB2 wQ  W=4 B=3
 41 White wG2 -wB1  W=4 B=3
 42 Black bB2 -bA2  W=5 B=3
 43 White wG2 -bQ  W=5 B=4
 44 Black bG2 bS2-  W=5 B=4
 45 White wS1 bG2-  W=5 B=4
 46 Black bG3 \bB2  W=5 B=4
 47 White wG1 bA2-  W=5 B=3
 48 Black bS1 /bG2  W=5 B=3
 49 White wG1 -bB2  W=5 B=3
 50 Black bS1 wS2-  W=5 B=3
 51 White wG3 /bA1  W=5 B=4
 52 Black bB2 wQ  W=4 B=4
 53 White wA3 -wS2  W=4 B=5
 54 Black bB2 bA2  W=4 B=5
 55 White wQ -bB2  W=3 B=5
 56 Black bA1 wS1\  W=3 B=5
 57 White wA2 /bG2  W=3 B=4
 58 Black bA1 bG3-  W=4 B=4
 59 White wA2 wG3\  W=4 B=5
 60 Black bA3 -bS2  W=5 B=5
 61 White wA1 /bG1  W=5 B=4
 62 Black bB2 bA1  W=5 B=4
 63 White wA2 -wA3  W=5 B=4
 64 Black bB2 bG3  W=5 B=4
 65 White wA2 -wB1  W=5 B=3
 66 Black bB2 bA1  W=5 B=3
 67 White wB1 -wG3  W=5 B=4
 68 Black bB2 wQ  W=5 B=4
 69 White wA1 wG3\  W=5 B=5
 70 Black bB2 -bA3  W=6 B=5
```

## roll-d80-random-greedy:2

White: roll-d80-random. Black: greedy.
Result: BlackWins (rules), 64 plies, score for roll-d80-random = 0.
Final rings: white 6, black 1.

Walked off a ring:
- ply 14 Black `bQ -wS2`: White's queen ring 3 -> 2

```
  1 White wB1  W=- B=-
  2 Black bS1 -wB1  W=- B=-
  3 White wS1 wB1\  W=- B=-
  4 Black bS2 -bS1  W=- B=-
  5 White wB2 wS1\  W=- B=-
  6 Black bB1 /bS1  W=- B=-
  7 White wQ /wB2  W=1 B=-
  8 Black bQ bB1\  W=1 B=1
  9 White wG1 wB1-  W=1 B=1
 10 Black bQ -wQ  W=2 B=1
 11 White wS2 wB2-  W=2 B=1
 12 Black bB1 bS1  W=2 B=1
 13 White wS2 /wQ  W=3 B=2
 14 Black bQ -wS2  W=2 B=1
 15 White wA1 wG1-  W=2 B=1
 16 Black bS2 -wB2  W=3 B=1
 17 White wA1 /wS2  W=3 B=2
 18 Black bQ -wA1  W=3 B=1
 19 White wB2 wS1  W=2 B=1
 20 Black bB1 bS1/  W=2 B=1
 21 White wB2 wG1\  W=2 B=1
 22 Black bS1 -wQ  W=3 B=1
 23 White wG1 -wS2  W=3 B=2
 24 Black bQ /wA1  W=3 B=1
 25 White wS2 wA1\  W=2 B=2
 26 Black bQ /wS2  W=2 B=1
 27 White wA2 -wG1  W=2 B=1
 28 Black bB1 wB1/  W=2 B=1
 29 White wA2 bQ\  W=2 B=2
 30 Black bB1 \wB1  W=2 B=2
 31 White wG2 -wA1  W=2 B=2
 32 Black bB1 wB1/  W=2 B=2
 33 White wG3 /wG2  W=2 B=2
 34 Black bB1 \wB1  W=2 B=2
 35 White wA2 /bQ  W=2 B=2
 36 Black bB1 wB1/  W=2 B=2
 37 White wA3 -wB1  W=2 B=2
 38 Black bB1 wB1-  W=2 B=2
 39 White wA3 -bQ  W=2 B=3
 40 Black bQ wA2-  W=2 B=1
 41 White wS2 bQ-  W=2 B=2
 42 Black bB1 wB1/  W=2 B=2
 43 White wA1 wA3-  W=2 B=3
 44 Black bB1 \wB1  W=2 B=3
 45 White wA2 /wS2  W=2 B=3
 46 Black bB1 -wB1  W=2 B=3
 47 White wB2 wS1  W=2 B=3
 48 Black bB2 -bS2  W=2 B=3
 49 White wA2 -bQ  W=2 B=3
 50 Black bB2 bS1  W=2 B=3
 51 White wA2 wA1-  W=2 B=3
 52 Black bQ /wS2  W=2 B=1
 53 White wB2 wB1  W=2 B=1
 54 Black bB2 wQ  W=2 B=1
 55 White wB2 bB1  W=2 B=1
 56 Black bG1 bB2\  W=3 B=1
 57 White wB2 \bB1  W=3 B=1
 58 Black bG2 bB2-  W=4 B=1
 59 White wB2 bB1  W=4 B=1
 60 Black bG3 -bS2  W=4 B=1
 61 White wB2 -wS1  W=4 B=1
 62 Black bG3 -bG1  W=5 B=1
 63 White wB1 wS1  W=5 B=1
 64 Black bB2 wB1\  W=6 B=1
```

## budget-0.1-greedy:0

White: mcts-0.1s. Black: greedy.
Result: BlackWins (rules), 56 plies, score for mcts-0.1s = 0.
Final rings: white 6, black 5.

Walked off a ring:
- ply 23 White `wB2 bQ`: Black's queen ring 3 -> 2
- ply 53 White `wB2 bQ`: Black's queen ring 5 -> 4

```
  1 White wB1  W=- B=-
  2 Black bS1 -wB1  W=- B=-
  3 White wA1 wB1-  W=- B=-
  4 Black bS2 -bS1  W=- B=-
  5 White wA2 /wA1  W=- B=-
  6 Black bB1 /bS1  W=- B=-
  7 White wQ wA1/  W=1 B=-
  8 Black bQ bB1\  W=1 B=1
  9 White wA2 -bQ  W=1 B=2
 10 Black bQ wA2\  W=1 B=1
 11 White wB2 -wA2  W=1 B=1
 12 Black bS2 -wQ  W=2 B=1
 13 White wA1 -bQ  W=1 B=2
 14 Black bQ wA1\  W=1 B=1
 15 White wB2 wA1  W=1 B=1
 16 Black bB2 -bS1  W=1 B=1
 17 White wB2 bQ  W=1 B=1
 18 Black bB2 bB1  W=1 B=1
 19 White wA3 /wB2  W=1 B=2
 20 Black bB2 /wB1  W=1 B=2
 21 White wB2 bQ\  W=1 B=3
 22 Black bS1 bS2/  W=2 B=3
 23 White wB2 bQ  W=2 B=2
 24 Black bS1 wQ\  W=2 B=2
 25 White wB2 -bQ  W=2 B=3
 26 Black bQ wA3-  W=2 B=1
 27 White wG1 -wB2  W=2 B=1
 28 Black bG1 \bB1  W=2 B=1
 29 White wG1 wA1\  W=2 B=2
 30 Black bQ wA3\  W=2 B=1
 31 White wB2 wA3  W=2 B=1
 32 Black bG1 /bB2  W=2 B=1
 33 White wB2 bQ  W=2 B=1
 34 Black bG1 bS2/  W=3 B=1
 35 White wG2 -wB2  W=3 B=2
 36 Black bG2 \bB1  W=3 B=2
 37 White wB2 wG2  W=3 B=2
 38 Black bQ wB2\  W=3 B=1
 39 White wB2 bQ  W=3 B=1
 40 Black bG2 /bB2  W=3 B=1
 41 White wS1 wB2\  W=3 B=2
 42 Black bG3 bB2\  W=3 B=2
 43 White wG3 wA3\  W=3 B=3
 44 Black bG3 -wB1  W=3 B=3
 45 White wS2 -wB2  W=3 B=4
 46 Black bG3 -bS1  W=4 B=4
 47 White wB2 wG2  W=4 B=4
 48 Black bG3 bG1-  W=4 B=4
 49 White wB2 bQ  W=4 B=4
 50 Black bA1 bB2\  W=4 B=4
 51 White wB2 -wS1  W=4 B=5
 52 Black bA1 -bS1  W=5 B=5
 53 White wB2 bQ  W=5 B=4
 54 Black bA2 bB2\  W=5 B=4
 55 White wB2 wG3\  W=5 B=5
 56 Black bA2 bG3\  W=6 B=5
```

## explore-c5:6

White: c5. Black: greedy.
Result: BlackWins (rules), 48 plies, score for c5 = 0.
Final rings: white 6, black 4.

Walked off a ring:
- ply 23 White `wB2 bQ`: Black's queen ring 3 -> 2

```
  1 White wB1  W=- B=-
  2 Black bS1 -wB1  W=- B=-
  3 White wA1 wB1-  W=- B=-
  4 Black bS2 -bS1  W=- B=-
  5 White wA2 wA1\  W=- B=-
  6 Black bB1 /bS1  W=- B=-
  7 White wQ wA1/  W=1 B=-
  8 Black bQ -bS2  W=1 B=1
  9 White wA2 bQ/  W=1 B=2
 10 Black bQ -wA2  W=1 B=1
 11 White wA3 wA1\  W=1 B=1
 12 Black bB1 bS2  W=1 B=1
 13 White wA3 /bQ  W=1 B=2
 14 Black bB1 wA2-  W=1 B=2
 15 White wB2 -wA3  W=1 B=2
 16 Black bB2 /bS1  W=1 B=2
 17 White wB2 wA3  W=1 B=2
 18 Black bB2 bS1  W=1 B=2
 19 White wB2 bQ  W=1 B=2
 20 Black bS2 /wA3  W=1 B=2
 21 White wB2 bQ/  W=1 B=3
 22 Black bB2 bB1-  W=1 B=3
 23 White wB2 bQ  W=1 B=2
 24 Black bB2 -wQ  W=2 B=2
 25 White wA1 wB2/  W=1 B=3
 26 Black bG1 bB1/  W=1 B=3
 27 White wB2 /wA2  W=1 B=4
 28 Black bQ -wA1  W=1 B=1
 29 White wG1 wA1/  W=1 B=1
 30 Black bG1 -bS1  W=1 B=1
 31 White wG1 -wA2  W=1 B=2
 32 Black bQ \wA1  W=1 B=1
 33 White wG1 bQ-  W=1 B=2
 34 Black bQ \wG1  W=1 B=1
 35 White wS1 wG1-  W=1 B=1
 36 Black bG1 /wQ  W=2 B=1
 37 White wS1 \bQ  W=2 B=2
 38 Black bB2 wQ  W=1 B=2
 39 White wS2 \wA3  W=1 B=2
 40 Black bG2 \bB2  W=2 B=2
 41 White wS2 -wG1  W=2 B=3
 42 Black bG3 bB2\  W=3 B=3
 43 White wG2 -wA1  W=3 B=3
 44 Black bA1 bG2-  W=4 B=3
 45 White wG2 wS1-  W=4 B=4
 46 Black bA2 bA1\  W=5 B=4
 47 White wG3 -wA2  W=5 B=4
 48 Black bB2 -wQ  W=6 B=4
```

## roll-d24-random-greedy:2

White: roll-d24-random. Black: greedy.
Result: BlackWins (rules), 48 plies, score for roll-d24-random = 0.
Final rings: white 6, black 3.

Walked off a ring:
- ply 34 Black `bB2 wQ`: White's queen ring 3 -> 2
- ply 45 White `wB2 bQ`: Black's queen ring 4 -> 3

```
  1 White wG1  W=- B=-
  2 Black bS1 -wG1  W=- B=-
  3 White wB1 wG1\  W=- B=-
  4 Black bS2 -bS1  W=- B=-
  5 White wA1 wG1/  W=- B=-
  6 Black bB1 /bS1  W=- B=-
  7 White wQ wB1-  W=1 B=-
  8 Black bQ bB1\  W=1 B=1
  9 White wA1 /bQ  W=1 B=2
 10 Black bS2 -wA1  W=1 B=2
 11 White wS1 wG1/  W=1 B=2
 12 Black bB2 -bB1  W=1 B=2
 13 White wB2 wA1\  W=1 B=2
 14 Black bS2 wB2\  W=1 B=2
 15 White wS2 wS1-  W=1 B=2
 16 Black bB2 bB1  W=1 B=2
 17 White wG2 wS1/  W=1 B=2
 18 Black bG1 -bB2  W=1 B=2
 19 White wG2 -wB1  W=1 B=3
 20 Black bG1 wQ-  W=2 B=3
 21 White wG3 wS2/  W=2 B=3
 22 Black bB2 wG2  W=2 B=3
 23 White wA2 wG3-  W=2 B=3
 24 Black bB1 bS1  W=2 B=2
 25 White wA2 -bQ  W=2 B=3
 26 Black bB2 bB1  W=2 B=3
 27 White wA2 /wB1  W=2 B=3
 28 Black bS2 /wQ  W=3 B=3
 29 White wB1 wG2  W=2 B=3
 30 Black bB2 wB1  W=2 B=3
 31 White wB2 wA1  W=2 B=3
 32 Black bB2 -wQ  W=3 B=3
 33 White wB2 bQ  W=3 B=3
 34 Black bB2 wQ  W=2 B=3
 35 White wB2 wA1  W=2 B=3
 36 Black bG2 /bG1  W=3 B=3
 37 White wB2 bQ  W=3 B=3
 38 Black bB1 wB1  W=3 B=3
 39 White wB2 -bB1  W=3 B=4
 40 Black bB1 -bB2  W=4 B=4
 41 White wB1 bQ  W=4 B=4
 42 Black bG3 /bG2  W=4 B=4
 43 White wB1 wA1  W=4 B=4
 44 Black bA1 bG2\  W=4 B=4
 45 White wB2 bQ  W=4 B=3
 46 Black bA1 wS2\  W=5 B=3
 47 White wG1 bG3\  W=5 B=3
 48 Black bB2 -bA1  W=6 B=3
```

## roll-default-vs-d80-heuristic:1

White: roll-d80-heuristic. Black: mcts-0.5s.
Result: BlackWins (rules), 48 plies, score for mcts-0.5s = 1.
Final rings: white 6, black 5.

Walked off a ring:
- ply 22 Black `bB1 wB2`: White's queen ring 4 -> 3
- ply 41 White `wA2 bG3\`: Black's queen ring 4 -> 3

```
  1 White wB1  W=- B=-
  2 Black bG1 \wB1  W=- B=-
  3 White wA1 wB1-  W=- B=-
  4 Black bA1 \bG1  W=- B=-
  5 White wB2 /wB1  W=- B=-
  6 Black bA2 -bG1  W=- B=-
  7 White wQ /wA1  W=3 B=-
  8 Black bQ -bA1  W=3 B=2
  9 White wA1 bQ/  W=2 B=3
 10 Black bA2 wQ-  W=3 B=2
 11 White wB2 wQ  W=2 B=2
 12 Black bB1 bA2-  W=2 B=2
 13 White wG1 \wA1  W=2 B=2
 14 Black bB1 bA2  W=2 B=2
 15 White wG2 wG1-  W=2 B=2
 16 Black bB1 wB2  W=2 B=2
 17 White wG2 /bQ  W=2 B=3
 18 Black bA3 /bB1  W=3 B=3
 19 White wS1 -wG1  W=3 B=3
 20 Black bB1 /bA2  W=4 B=3
 21 White wS2 wG1-  W=4 B=3
 22 Black bB1 wB2  W=3 B=3
 23 White wG3 /wG2  W=3 B=3
 24 Black bB1 -wB2  W=4 B=3
 25 White wA2 -wG2  W=4 B=3
 26 Black bB2 bA2/  W=4 B=3
 27 White wA2 -wA1  W=4 B=4
 28 Black bS1 -bB1  W=4 B=4
 29 White wA2 -bQ  W=4 B=4
 30 Black bB2 wB1-  W=5 B=4
 31 White wA3 -wG2  W=5 B=4
 32 Black bG2 bB2/  W=5 B=4
 33 White wA3 bG2\  W=5 B=4
 34 Black bA2 wB2\  W=5 B=4
 35 White wA3 -bA3  W=5 B=4
 36 Black bA3 bB2\  W=5 B=4
 37 White wS2 \bG2  W=5 B=4
 38 Black bS2 bA3\  W=5 B=4
 39 White wA3 /bS2  W=5 B=4
 40 Black bG3 bS2-  W=5 B=4
 41 White wA2 bG3\  W=5 B=3
 42 Black bA3 -bA2  W=5 B=3
 43 White wA3 -bA3  W=5 B=3
 44 Black bA3 bB2\  W=5 B=3
 45 White wA3 -wA1  W=5 B=4
 46 Black bS1 wG2\  W=5 B=4
 47 White wA2 -bQ  W=5 B=5
 48 Black bS1 -bA2  W=6 B=5
```

## ladder-1-5:1

White: mcts-5s. Black: mcts-1s.
Result: WhiteWins (rules), 43 plies, score for mcts-1s = 0.
Final rings: white 4, black 6.

Walked off a ring:
- ply 38 Black `bA1 /wG3`: White's queen ring 3 -> 2
- ply 39 White `wB2 bB1`: Black's queen ring 5 -> 4

```
  1 White wQ  W=0 B=-
  2 Black bB1 /wQ  W=1 B=-
  3 White wA1 \wQ  W=2 B=-
  4 Black bG1 -bB1  W=2 B=-
  5 White wS1 wQ-  W=3 B=-
  6 Black bQ /bB1  W=3 B=2
  7 White wS1 bQ\  W=2 B=3
  8 Black bS1 -bQ  W=2 B=4
  9 White wA1 \bG1  W=1 B=4
 10 Black bS1 wS1\  W=1 B=3
 11 White wA1 -bQ  W=1 B=4
 12 Black bG1 wQ\  W=2 B=3
 13 White wB1 -wA1  W=2 B=3
 14 Black bS1 /wA1  W=2 B=3
 15 White wA2 \wB1  W=2 B=3
 16 Black bS2 bG1-  W=2 B=3
 17 White wG1 wS1\  W=2 B=3
 18 Black bS2 \wQ  W=3 B=3
 19 White wA2 -wS1  W=3 B=4
 20 Black bS1 /wG1  W=3 B=4
 21 White wB2 wB1/  W=3 B=4
 22 Black bA1 -bS1  W=3 B=4
 23 White wB1 wA1  W=3 B=4
 24 Black bA2 /bA1  W=3 B=4
 25 White wB2 -bB1  W=3 B=5
 26 Black bA2 -wQ  W=4 B=5
 27 White wQ bG1/  W=1 B=5
 28 Black bA1 bS2-  W=2 B=5
 29 White wG2 -wB2  W=2 B=5
 30 Black bG2 bS2/  W=2 B=5
 31 White wB1 bQ  W=2 B=5
 32 Black bB1 wB1  W=2 B=4
 33 White wA3 wS1-  W=2 B=4
 34 Black bS1 wA3-  W=2 B=4
 35 White wG3 -wG1  W=2 B=4
 36 Black bG2 wQ\  W=3 B=4
 37 White wG2 -bG1  W=3 B=5
 38 Black bA1 /wG3  W=2 B=5
 39 White wB2 bB1  W=2 B=4
 40 Black bA1 wQ/  W=3 B=4
 41 White wG1 -wG2  W=3 B=5
 42 Black bS1 bA1\  W=4 B=5
 43 White wB2 /bG1  W=4 B=6
```
