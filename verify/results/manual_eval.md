# 사람이 라벨링한 표본으로 잰 판정 (자동 생성: verify/score_manual.py)

채점에서 뺀 낱말: {('test', '?'): 5}
라벨 수정 5건 (results/manual_sample_corrections.csv): Koordinate o→x, Anmarsch →x, Widerspruch o→x, Weiterflug o→x, Fortentwicklung o→x

## 연습용 (앞 100줄)

### 표본 그대로

채점한 낱말 100개 (사람이 합성어라 한 것 37, 아니라 한 것 63)

| | 판정: 합성어 맞음 | 판정: 합성어 아님 · 확인 못함 |
|---|---|---|
| **사람: 합성어 (o)** | 26 (TP) | 11 (FN) |
| **사람: 합성어 아님 (x)** | 1 (FP) | 62 (TN) |

같은 표를 판정 세 가지로 풀면:

| | 맞음 | 아님 | 확인 못함 |
|---|---|---|---|
| 사람: 합성어 | 26 | 11 | 0 |
| 사람: 합성어 아님 | 1 | 62 | 0 |

- 정밀도(‘맞음’ 중 사람도 합성어) 96.3% (95% 구간 81.7% ~ 99.3%, 표본의 합성어 비율에 따라 달라지는 값)
- 재현율(사람이 합성어라 한 것 중 ‘맞음’) 70.3% (54.2% ~ 82.5%)
- 특이도(사람이 합성어 아님이라 한 것 중 걸러 낸 것) 98.4% (91.5% ~ 99.7%)

### 층별 (Wiktionary 구분은 층 이름일 뿐 정답이 아니다)

| 층 | 채점 수 | 사람: 합성어 | 그중 ‘맞음’ | 사람: 아님 | 그중 ‘맞음’(FP) |
|---|---|---|---|---|---|
| compound | 35 | 28 | 21 | 7 | 0 |
| derivation | 33 | 6 | 3 | 27 | 0 |
| simple | 32 | 3 | 2 | 29 | 1 |

## 시험용 (뒤 300줄) — 주 결과

### 표본 그대로

채점한 낱말 295개 (사람이 합성어라 한 것 111, 아니라 한 것 184)

| | 판정: 합성어 맞음 | 판정: 합성어 아님 · 확인 못함 |
|---|---|---|
| **사람: 합성어 (o)** | 77 (TP) | 34 (FN) |
| **사람: 합성어 아님 (x)** | 7 (FP) | 177 (TN) |

같은 표를 판정 세 가지로 풀면:

| | 맞음 | 아님 | 확인 못함 |
|---|---|---|---|
| 사람: 합성어 | 77 | 34 | 0 |
| 사람: 합성어 아님 | 7 | 177 | 0 |

- 정밀도(‘맞음’ 중 사람도 합성어) 91.7% (95% 구간 83.8% ~ 95.9%, 표본의 합성어 비율에 따라 달라지는 값)
- 재현율(사람이 합성어라 한 것 중 ‘맞음’) 69.4% (60.3% ~ 77.2%)
- 특이도(사람이 합성어 아님이라 한 것 중 걸러 낸 것) 96.2% (92.4% ~ 98.1%)

### 층별 (Wiktionary 구분은 층 이름일 뿐 정답이 아니다)

| 층 | 채점 수 | 사람: 합성어 | 그중 ‘맞음’ | 사람: 아님 | 그중 ‘맞음’(FP) |
|---|---|---|---|---|---|
| compound | 104 | 74 | 55 | 30 | 5 |
| derivation | 96 | 20 | 13 | 76 | 2 |
| simple | 95 | 17 | 9 | 78 | 0 |

### 층 크기로 가중한 추정 (합성어 사전에 없는 Wiktionary 명사 22,251개 기준)

- 정밀도 93.5% (95% 구간 85.5% ~ 99.1%)
- 재현율 59.7% (95% 구간 45.3% ~ 73.9%)
- 특이도 98.9% (95% 구간 97.6% ~ 99.9%)

이 가중은 ‘Wiktionary 구분이 같은 낱말은 사람 판단의 비율도 비슷하다’고 가정한다. 구분이 층 이름으로만 쓰였고 정답이 아니라서, 정확한 모집단 값이 아니라 표본 그대로의 수치를 보정해서 보는 용도다.

### 틀린 판정

**FP — 사람은 합성어가 아니라 했는데 ‘합성어 맞음’:**

- `Astronomie` → Astro + Nomie (compound, 보통)
- `Mountainbiker` → Mountain + Biker (derivation, 드묾)
- `Gegenspielerin` → Gegen + Spielerin (derivation, 드묾)
- `Petrischale` → Petri + Schale (compound, 드묾)
- `Sinologie` → Sin + Logie (compound, 드묾)
- `Aberration` → Aber + Ration (compound, 드묾)
- `Beachvolleyball` → Beach + Volleyball (compound, 보통)

**FN — 사람은 합성어라 했는데 ‘맞음’이 아님:**

- 확인 못함 · simplex: 21개 — Nelkenöl, Nießbrauch, Schmieröl, Eisprung, Cyclohexan, Ölfleck, Sämann, Milliampere
- 아님 · suffix: 5개 — Nichtraucherin, Astrophysikerin, Geophysiker, Kategorisierung, Briefchen
- 확인 못함 · derived: 3개 — Handtäschchen, Drittklässler, Personalerin
- 아님 · loan: 2개 — Barkasse, Pastinake
- 아님 · syllable: 1개 — Denkungsart
- 아님 · proper: 1개 — Transrapid
- 아님 · element: 1개 — Offenbacher
