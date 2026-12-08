# 평가 표 (run_eval.py 가 만든 것 — 손으로 고치지 않는다)

## 1. 평가 항목

| 부류 | dev | test |
|---|---|---|
| compound | 5845 | 12343 |
| noncompound | 1670 | 3811 |
| pseudo | 1893 | 4107 |

실제 합성어 중 시스템의 합성어 사전에 없는 것(unseen): dev 2159, test 4740

## 2. 규칙 고르기 (dev, unseen)

### 근거를 하나씩 더해 보기 (문턱값은 페이지의 값)

| 규칙 | A n | A TP | A FP | A FN | A TN | A 정밀도 | A 재현율 | A 특이도 | A F1 | A MCC | B 정밀도 | B 재현율 | B 특이도 | B MCC |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 판정 넣기 전 (분해가 나오면 모두 합성어로 봄) | 1986 | 1810 | 176 | 0 | 0 | 0.911 | 1.000 | 0.000 | 0.954 | – | 0.884 | 0.603 | 0.952 | 0.615 |
| 빈도만 (모든 요소 zipf ≥ 3.0) | 1986 | 1468 | 65 | 342 | 111 | 0.958 | 0.811 | 0.631 | 0.878 | 0.299 | 0.897 | 0.562 | 0.961 | 0.597 |
| 분석기만 | 1986 | 1521 | 76 | 289 | 100 | 0.952 | 0.840 | 0.568 | 0.893 | 0.292 | 0.958 | 0.542 | 0.985 | 0.624 |
| 분석기 + 합성어 | 1986 | 1667 | 95 | 143 | 81 | 0.946 | 0.921 | 0.460 | 0.933 | 0.343 | 0.952 | 0.579 | 0.982 | 0.647 |
| 분석기 + 합성어 + 이름 | 1986 | 1698 | 102 | 112 | 74 | 0.943 | 0.938 | 0.420 | 0.941 | 0.350 | 0.937 | 0.588 | 0.976 | 0.643 |
| 네 근거 (핵어 검사 없음) | 1986 | 1792 | 105 | 18 | 71 | 0.945 | 0.990 | 0.403 | 0.967 | 0.540 | 0.937 | 0.592 | 0.976 | 0.646 |
| 네 근거 + 핵어: 분석기 첫 품사만 | 1986 | 1762 | 96 | 48 | 80 | 0.948 | 0.974 | 0.455 | 0.961 | 0.495 | 0.943 | 0.579 | 0.979 | 0.640 |
| 네 근거 + 핵어: 분석기의 명사 읽기까지 | 1986 | 1773 | 100 | 37 | 76 | 0.947 | 0.980 | 0.432 | 0.963 | 0.505 | 0.942 | 0.584 | 0.978 | 0.644 |
| 낱말 전체 검사 넣기 전 (요소 검사만: 네 근거 + 핵어 세 근거) | 1986 | 1786 | 100 | 24 | 76 | 0.947 | 0.987 | 0.432 | 0.967 | 0.544 | 0.942 | 0.589 | 0.978 | 0.647 |
| 페이지의 판정 (요소 검사 + 낱말 전체 검사) | 1986 | 1752 | 97 | 58 | 79 | 0.948 | 0.968 | 0.449 | 0.958 | 0.467 | 0.965 | 0.581 | 0.987 | 0.657 |

### 문턱값 격자 252가지 중 A MCC 가 높은 10가지

| 규칙 | A n | A TP | A FP | A FN | A TN | A 정밀도 | A 재현율 | A 특이도 | A F1 | A MCC | B 정밀도 | B 재현율 | B 특이도 | B MCC |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 합성어 어원 K=1 · 이름 Z=3.5 · 말뭉치 6자·2.0 · 핵어 K=1 | 1986 | 1784 | 97 | 26 | 79 | 0.948 | 0.986 | 0.449 | 0.967 | 0.552 | 0.944 | 0.587 | 0.979 | 0.648 |
| 합성어 어원 K=1 · 이름 Z=3.5 · 말뭉치 7자·2.0 · 핵어 K=1 | 1986 | 1783 | 97 | 27 | 79 | 0.948 | 0.985 | 0.449 | 0.966 | 0.549 | 0.944 | 0.587 | 0.979 | 0.647 |
| 합성어 어원 K=1 · 이름 Z=3.5 · 말뭉치 7자·1.5 · 핵어 K=1 | 1986 | 1783 | 97 | 27 | 79 | 0.948 | 0.985 | 0.449 | 0.966 | 0.549 | 0.944 | 0.587 | 0.979 | 0.647 |
| 합성어 어원 K=1 · 이름 Z=4.0 · 말뭉치 6자·2.0 · 핵어 K=1 | 1986 | 1776 | 93 | 34 | 83 | 0.950 | 0.981 | 0.472 | 0.966 | 0.546 | 0.953 | 0.587 | 0.982 | 0.653 |
| 합성어 어원 K=1 · 이름 Z=3.0 · 말뭉치 7자·2.0 · 핵어 K=1 | 1986 | 1786 | 100 | 24 | 76 | 0.947 | 0.987 | 0.432 | 0.967 | 0.544 | 0.942 | 0.589 | 0.978 | 0.647 |
| 합성어 어원 K=1 · 이름 Z=3.0 · 말뭉치 6자·2.0 · 핵어 K=1 | 1986 | 1786 | 100 | 24 | 76 | 0.947 | 0.987 | 0.432 | 0.967 | 0.544 | 0.942 | 0.589 | 0.978 | 0.647 |
| 합성어 어원 K=1 · 이름 Z=3.0 · 말뭉치 7자·1.5 · 핵어 K=1 | 1986 | 1786 | 100 | 24 | 76 | 0.947 | 0.987 | 0.432 | 0.967 | 0.544 | 0.942 | 0.589 | 0.978 | 0.647 |
| 합성어 어원+파생목록 K=2 · 이름 Z=3.0 · 말뭉치 6자·2.0 · 핵어 K=1 | 1986 | 1774 | 93 | 36 | 83 | 0.950 | 0.980 | 0.472 | 0.965 | 0.541 | 0.941 | 0.586 | 0.978 | 0.644 |
| 합성어 어원+파생목록 K=2 · 이름 Z=4.0 · 말뭉치 6자·2.0 · 핵어 K=1 | 1986 | 1755 | 83 | 55 | 93 | 0.955 | 0.970 | 0.528 | 0.962 | 0.539 | 0.951 | 0.582 | 0.982 | 0.648 |
| 합성어 어원 K=1 · 이름 Z=4.0 · 말뭉치 7자·2.0 · 핵어 K=1 | 1986 | 1773 | 93 | 37 | 83 | 0.950 | 0.980 | 0.472 | 0.965 | 0.538 | 0.953 | 0.586 | 0.982 | 0.652 |

격자 1위: **합성어 어원 K=1 · 이름 Z=3.5 · 말뭉치 6자·2.0 · 핵어 K=1**. 페이지에 적용한 값(rule.py): **합성어 어원 K=1 · 이름 Z=3.0 · 말뭉치 7자·2.0 · 핵어 K=1 · 낱말 전체 검사(글자 통계로 찾은 분해만): 3자 이하 요소는 합성어 1개 이상에 쓰임 · 낱말 빈도 검사 없음**.

## 3. test 결과 (95% 신뢰구간: 부트스트랩 1,000회)

| 행렬 | 범위 | 사전 | n | TP | FP | FN | TN | 제외(불확실) | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B | unseen | on | 12658 | 3836 | 146 | 904 | 7772 | – | 0.963 [0.958, 0.969] | 0.809 [0.797, 0.820] | 0.982 [0.979, 0.984] | 0.880 [0.872, 0.886] | 0.824 [0.814, 0.834] |
| B | all | on | 20261 | 11236 | 146 | 1107 | 7772 | – | 0.987 [0.985, 0.989] | 0.910 [0.905, 0.915] | 0.982 [0.979, 0.985] | 0.947 [0.944, 0.950] | 0.877 [0.870, 0.883] |
| B | all | off | 20261 | 10403 | 125 | 1940 | 7793 | – | 0.988 [0.986, 0.990] | 0.843 [0.837, 0.850] | 0.984 [0.981, 0.987] | 0.910 [0.906, 0.914] | 0.808 [0.800, 0.815] |
| A | unseen | on | 4434 | 3853 | 252 | 156 | 173 | 178 | 0.939 [0.930, 0.945] | 0.961 [0.955, 0.967] | 0.407 [0.359, 0.454] | 0.950 [0.945, 0.955] | 0.413 [0.365, 0.459] |
| A | all | on | 11981 | 11225 | 259 | 313 | 184 | 212 | 0.977 [0.974, 0.980] | 0.973 [0.970, 0.976] | 0.415 [0.370, 0.462] | 0.975 [0.973, 0.977] | 0.367 [0.325, 0.406] |
| A | seen | on | 7547 | 7372 | 7 | 157 | 11 | 34 | 0.999 [0.998, 1.000] | 0.979 [0.976, 0.982] | 0.611 [0.389, 0.842] | 0.989 [0.987, 0.991] | 0.195 [0.109, 0.277] |
| A | all | off | 11491 | 10355 | 213 | 730 | 193 | 205 | 0.980 [0.977, 0.983] | 0.934 [0.929, 0.939] | 0.475 [0.424, 0.524] | 0.956 [0.954, 0.959] | 0.278 [0.244, 0.311] |
| E | unseen | on | 9852 | 9307 | 297 | 88 | 160 | 229 | 0.969 [0.966, 0.972] | 0.991 [0.989, 0.993] | 0.350 [0.306, 0.394] | 0.980 [0.978, 0.982] | 0.458 [0.413, 0.504] |
| E | all | on | 25527 | 24844 | 306 | 207 | 170 | 265 | 0.988 [0.987, 0.989] | 0.992 [0.991, 0.993] | 0.357 [0.314, 0.401] | 0.990 [0.989, 0.991] | 0.391 [0.349, 0.433] |

## 4. 비교 (test, unseen)

### 행렬 A — 같은 분해에 다른 판정 규칙

| 판정 규칙 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 판정 넣기 전 (분해가 나오면 모두 합성어로 봄) | 4434 | 4009 | 425 | 0 | 0 | 0.904 | 1.000 | 0.000 | 0.950 | – |
| 빈도만 (모든 요소 zipf ≥ 3.0) | 4434 | 3207 | 163 | 802 | 262 | 0.952 | 0.800 | 0.617 | 0.869 | 0.287 |
| 분석기만 | 4434 | 3311 | 204 | 698 | 221 | 0.942 | 0.826 | 0.520 | 0.880 | 0.251 |
| 분석기 + 합성어 | 4434 | 3712 | 248 | 297 | 177 | 0.937 | 0.926 | 0.416 | 0.932 | 0.326 |
| 분석기 + 합성어 + 이름 | 4434 | 3771 | 281 | 238 | 144 | 0.931 | 0.941 | 0.339 | 0.936 | 0.293 |
| 네 근거 (핵어 검사 없음) | 4434 | 3948 | 287 | 61 | 138 | 0.932 | 0.985 | 0.325 | 0.958 | 0.440 |
| 네 근거 + 핵어: 분석기 첫 품사만 | 4434 | 3838 | 254 | 171 | 171 | 0.938 | 0.957 | 0.402 | 0.948 | 0.397 |
| 네 근거 + 핵어: 분석기의 명사 읽기까지 | 4434 | 3886 | 268 | 123 | 157 | 0.935 | 0.969 | 0.369 | 0.952 | 0.410 |
| 낱말 전체 검사 넣기 전 (요소 검사만: 네 근거 + 핵어 세 근거) | 4434 | 3935 | 271 | 74 | 154 | 0.936 | 0.982 | 0.362 | 0.958 | 0.458 |
| 페이지의 판정 (요소 검사 + 낱말 전체 검사) | 4434 | 3853 | 252 | 156 | 173 | 0.939 | 0.961 | 0.407 | 0.950 | 0.413 |

### 행렬 B — 다른 도구

| 도구 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 페이지의 판정 | 12658 | 3836 | 146 | 904 | 7772 | 0.963 | 0.809 | 0.982 | 0.880 | 0.824 |
| 낱말 전체 검사 넣기 전 (요소 검사만: 네 근거 + 핵어 세 근거) | 12658 | 2924 | 158 | 1816 | 7760 | 0.949 | 0.617 | 0.980 | 0.748 | 0.673 |
| 판정 넣기 전 (분해기가 분해를 내면 모두 합성어로 봄) | 12658 | 3009 | 374 | 1731 | 7544 | 0.889 | 0.635 | 0.953 | 0.741 | 0.643 |
| 3단계 판정 (나눌 자리 찾기 넣기 전) | 12658 | 2869 | 90 | 1871 | 7828 | 0.970 | 0.605 | 0.989 | 0.745 | 0.679 |
| 4단계 판정 (철자 검사 넣기 전) | 12658 | 3860 | 328 | 880 | 7590 | 0.922 | 0.814 | 0.959 | 0.865 | 0.795 |
| 5단계 판정 (사전 조회 넣기 전) | 12658 | 3839 | 189 | 901 | 7729 | 0.953 | 0.810 | 0.976 | 0.876 | 0.817 |
| 빈도만 (모든 요소 zipf ≥ 3.0) | 12658 | 2680 | 306 | 2060 | 7612 | 0.897 | 0.565 | 0.961 | 0.694 | 0.601 |
| CharSplit 단독 (점수 ≥ 0) | 12658 | 3648 | 1057 | 1092 | 6861 | 0.775 | 0.770 | 0.867 | 0.772 | 0.637 |
| CharSplit 단독 (점수 ≥ 0.4, dev 에서 정함) | 12658 | 3442 | 607 | 1298 | 7311 | 0.850 | 0.726 | 0.923 | 0.783 | 0.674 |
| HanTa 단독 (내용 형태소 2개 이상) | 12658 | 2886 | 127 | 1854 | 7791 | 0.958 | 0.609 | 0.984 | 0.745 | 0.674 |
| 페이지의 판정, 합성어 사전 끔 | 12658 | 3493 | 125 | 1247 | 7793 | 0.966 | 0.737 | 0.984 | 0.836 | 0.772 |

같은 낱말에서 견준 차이 (95% 구간, 부트스트랩):

- 페이지 − HanTa 단독: MCC +0.151 [+0.140, +0.162] · 판정이 다른 낱말 1293개 (페이지만 맞음 1112, HanTa 단독만 맞음 181)
- 페이지 − CharSplit 단독(점수 ≥ 0.4): MCC +0.150 [+0.136, +0.165] · 판정이 다른 낱말 1881개 (페이지만 맞음 1368, CharSplit 단독(점수 ≥ 0.4)만 맞음 513)

## 5. 입력 부류 × 페이지 판정 (test, unseen)

| 입력 부류 | 합성어 맞음(ok) | 분해했지만 아님(bad) | 분해 없음(none) | 합계 |
|---|---|---|---|---|
| compound | 3836 | 229 | 675 | 4740 |
| noncompound | 98 | 1884 | 1829 | 3811 |
| pseudo | 48 | 176 | 3883 | 4107 |

| 입력 부류 | derived | element | head | loan | ok | prefix | proper | short | simplex | suffix | syllable | typo | unknown |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| compound | 29 | 65 | 18 | 3 | 3836 | 60 | 33 | 18 | 173 | 9 | 2 | 21 | 473 |
| noncompound | 173 | 94 | 10 | 701 | 98 | 339 | 162 | 26 | 1641 | 541 | 10 | 1 | 15 |
| pseudo | 2 | 34 | 2 | 0 | 48 | 1 | 0 | 1 | 0 | 0 | 0 | 138 | 3881 |

### 없는 말 — 편집 종류별

| 편집 | 합성어 맞음(ok) = 틀림 | 분해했지만 아님 | 분해 없음 | ok 비율 |
|---|---|---|---|---|
| sub | 25 | 82 | 2294 | 0.010 |
| swap | 10 | 42 | 964 | 0.010 |
| del | 13 | 52 | 625 | 0.019 |

## 6. 층별 (행렬 A, test, 전체 입력)

### 입력 부류

| 입력 부류 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 실제 합성어 | 11463 | 11131 | 46 | 262 | 24 | 0.996 | 0.977 | 0.343 | 0.986 | 0.160 |
| 없는 말 | 220 | 1 | 182 | 0 | 37 | 0.005 | 1.000 | 0.169 | 0.011 | 0.030 |
| 합성어가 아닌 낱말 | 298 | 93 | 31 | 51 | 123 | 0.750 | 0.646 | 0.799 | 0.694 | 0.451 |

### 요소 수

| 요소 수 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 10665 | 10003 | 188 | 294 | 180 | 0.982 | 0.971 | 0.489 | 0.977 | 0.408 |
| 3 이상 | 1316 | 1222 | 71 | 19 | 4 | 0.945 | 0.985 | 0.053 | 0.965 | 0.067 |

### 연결요소

| 연결요소 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 없음 | 8854 | 8183 | 239 | 265 | 167 | 0.972 | 0.969 | 0.411 | 0.970 | 0.369 |
| 있음 | 3127 | 3042 | 20 | 48 | 17 | 0.994 | 0.985 | 0.460 | 0.989 | 0.337 |

### 낱말 길이

| 낱말 길이 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 13–16자 | 3272 | 3151 | 58 | 54 | 9 | 0.982 | 0.983 | 0.134 | 0.983 | 0.121 |
| 17자 이상 | 1576 | 1511 | 36 | 23 | 6 | 0.977 | 0.985 | 0.143 | 0.981 | 0.153 |
| 8자 이하 | 1289 | 1053 | 32 | 78 | 126 | 0.971 | 0.931 | 0.797 | 0.950 | 0.655 |
| 9–12자 | 5844 | 5510 | 133 | 158 | 43 | 0.976 | 0.972 | 0.244 | 0.974 | 0.203 |

### 낱말 빈도(zipf)

| 낱말 빈도(zipf) | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 (말뭉치에 없음) | 2775 | 2464 | 210 | 59 | 42 | 0.921 | 0.977 | 0.167 | 0.948 | 0.220 |
| 0–2 | 3419 | 3312 | 9 | 88 | 10 | 0.997 | 0.974 | 0.526 | 0.986 | 0.223 |
| 2–3 | 4214 | 4083 | 23 | 78 | 30 | 0.994 | 0.981 | 0.566 | 0.988 | 0.386 |
| 3 초과 | 1573 | 1366 | 17 | 88 | 102 | 0.988 | 0.940 | 0.857 | 0.963 | 0.646 |

### 합성어 사전 등재

| 합성어 사전 등재 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 없음 | 4434 | 3853 | 252 | 156 | 173 | 0.939 | 0.961 | 0.407 | 0.950 | 0.413 |
| 있음 | 7547 | 7372 | 7 | 157 | 11 | 0.999 | 0.979 | 0.611 | 0.989 | 0.195 |

## 7. 근거별 요소의 정답 라벨 (test, 전체 입력)

| 근거 | real | uncertain | nonword | notnoun |
|---|---|---|---|---|
| analyzer | 23612 | 94 | 231 | 24 |
| compounds | 897 | 47 | 42 | 0 |
| name | 113 | 36 | 27 | 0 |
| corpus | 251 | 11 | 2 | 0 |
| 근거 없음 | 178 | 77 | 150 | 0 |

## 8. 경계 일치 — 실제 합성어에서 페이지의 경계 vs 영어판 Wiktionary 의 경계 (test)

### 합성어 사전에 없는 입력 (unseen)

| 페이지 판정 | 같음 | 더 잘게 나눔 | 덜 나눔 | 어긋남 | 알 수 없음 | 합계 |
|---|---|---|---|---|---|---|
| ok | 3460 | 223 | 79 | 74 | 0 | 3836 |
| bad | 134 | 17 | 1 | 12 | 0 | 164 |

### 전체 입력

| 페이지 판정 | 같음 | 더 잘게 나눔 | 덜 나눔 | 어긋남 | 알 수 없음 | 합계 |
|---|---|---|---|---|---|---|
| ok | 10589 | 331 | 203 | 113 | 0 | 11236 |
| bad | 287 | 27 | 10 | 21 | 0 | 345 |

## 9. 정답 정의를 바꿔 보기 (행렬 A, test, unseen)

| 정답 정의 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 기본: 네 출처 중 둘 이상, 불확실은 제외 | 4434 | 3853 | 252 | 156 | 173 | 0.939 | 0.961 | 0.407 | 0.950 | 0.413 |
| 불확실을 양성으로 | 4612 | 3936 | 252 | 251 | 173 | 0.940 | 0.940 | 0.407 | 0.940 | 0.347 |
| 불확실을 음성으로 | 4612 | 3853 | 335 | 156 | 268 | 0.920 | 0.961 | 0.444 | 0.940 | 0.473 |
| 독일어판 Wiktionary(W) 빼고 셋 중 둘 이상 | 4340 | 3751 | 258 | 130 | 201 | 0.936 | 0.967 | 0.438 | 0.951 | 0.469 |
| 영어판 Wiktionary(E) 빼고 셋 중 둘 이상 | 4298 | 3690 | 277 | 138 | 193 | 0.930 | 0.964 | 0.411 | 0.947 | 0.439 |
| Hunspell 하나만 (품사 검사 없음) | 4612 | 3833 | 355 | 162 | 262 | 0.915 | 0.959 | 0.425 | 0.937 | 0.453 |

## 10. 오류 목록

`results/errors.csv` 에 4833줄 (행렬 A·B, 사전 켬·끔, test).

## 11. 합성어가 아닌 낱말인데 '합성어 맞음'을 받은 것 (test, unseen)

98건 (합성어가 아닌 낱말 3811건 중). 조각이 모두 실제 단어로 읽히고 낱말 전체 검사에도 걸리지 않으면 판정은 통과시킨다. 무작위 12건:

| 낱말 | 페이지의 분해 | 근거 |
|---|---|---|
| Enthärtung | Ent + Härtung | analyzer corpus |
| Darlehen | Dar + Lehen | analyzer analyzer |
| Vorsitzender | Vor + Sitzender | analyzer analyzer |
| Eisenstein | Eisen + Stein | analyzer analyzer |
| Telephon | Tele + Phon | analyzer compounds |
| Kipphebel | kipp + Hebel | analyzer compounds |
| Jahrzehnte | Jahr + Zehnte | analyzer analyzer |
| Hüftgelenk | Hüft + Gelenk | analyzer analyzer |
| Buchstabe | Buch + Stabe | analyzer analyzer |
| Altware | Alt + Ware | analyzer analyzer |
| Supraleiter | Supra + Leiter | compounds analyzer |
| Spargel | Spar + Gel | analyzer compounds |

## 12. 행렬 B 의 틀린 예 (test, unseen, 무작위)

### 합성어가 아닌데 '합성어 맞음'을 받은 것 (FP)

| 낱말 | 부류 | 페이지의 분해 | 근거 |
|---|---|---|---|
| Tuchware | noncompound | Tuch + Ware | analyzer analyzer |
| Fünfstroland | pseudo | Fünfst + Roland | analyzer name |
| Bargeldbezug | noncompound | Bar + Geld + Bezug | analyzer analyzer analyzer |
| Weichen | noncompound | Wei + Chen | analyzer compounds |
| Niederlegung | noncompound | Nieder + Legung | analyzer compounds |
| Mindesthaltbarkeit | noncompound | Mindest + Haltbarkeit | analyzer analyzer |
| Enthärtung | noncompound | Ent + Härtung | analyzer corpus |
| Singulärwert | noncompound | Singulär + Wert | analyzer analyzer |
| Hüftgelenk | noncompound | Hüft + Gelenk | analyzer analyzer |
| Visitation | noncompound | Visit + Ation | analyzer compounds |
| Vorsitzender | noncompound | Vor + Sitzender | analyzer analyzer |
| Kontrast | noncompound | Kont + Rast | analyzer analyzer |

### 실제 합성어인데 '합성어 맞음'을 받지 못한 것 (FN)

| 낱말 | 까닭(reason) | 페이지의 분해 | 근거 |
|---|---|---|---|
| Grabbeltisch | simplex | – | – |
| Unterglasur | derived | – | – |
| Styropor | simplex | – | – |
| Kaventsmann | unknown | – | – |
| Leadgitarre | element | Lead + Gitarre | - analyzer |
| Palladiumhydrid | unknown | – | – |
| Titanborid | unknown | – | – |
| Germaniumsulfid | unknown | – | – |
| Schwefelhalogenid | unknown | – | – |
| Schuhanzieher | element | Schuh + Anzieher | analyzer - |
| Scandiumchlorid | unknown | – | – |
| Unterstrich | prefix | – | – |

## 13. 낱말 전체 검사 (2단계) — 넣기 전과 뒤 (행렬 B, unseen)

낱말 전체 검사(글자 통계로 찾은 분해만): 3자 이하 요소는 합성어 1개 이상에 쓰임 · 낱말 빈도 검사 없음. 조건과 문턱값은 dev 에서 골랐다(select_whole.py).

### test

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 넣기 전 (요소 검사만) | 12658 | 2924 | 158 | 1816 | 7760 | 0.949 | 0.617 | 0.980 | 0.748 | 0.673 |
| 넣은 뒤 (페이지의 판정: 짧은 요소 검사) | 12658 | 2905 | 108 | 1835 | 7810 | 0.964 | 0.613 | 0.986 | 0.749 | 0.681 |
| 낱말 빈도 검사까지 켠 것 (꺼 둠) | 12658 | 2891 | 91 | 1849 | 7827 | 0.970 | 0.610 | 0.989 | 0.749 | 0.682 |
| 낱말 빈도 검사만 켠 것 (참고) | 12658 | 2910 | 129 | 1830 | 7789 | 0.958 | 0.614 | 0.984 | 0.748 | 0.677 |

뒤 − 전 (95% 구간, 같은 낱말에서 견준 부트스트랩): 정밀도 +0.015 [+0.011, +0.020] · 재현율 -0.004 [-0.006, -0.002] · 특이도 +0.006 [+0.005, +0.008] · F1 +0.002 [-0.000, +0.004] · MCC +0.008 [+0.005, +0.011]

낱말 빈도 검사를 켜면 − 지금 (95% 구간, 같은 낱말에서 견준 부트스트랩): 정밀도 +0.005 [+0.003, +0.008] · 재현율 -0.003 [-0.005, -0.002] · 특이도 +0.002 [+0.001, +0.003] · F1 -0.001 [-0.002, +0.001] · MCC +0.002 [-0.001, +0.004]

| 검사 | 실제 합성어 (잘못 막음) | 합성어가 아닌 낱말 (거름) | 없는 말 (거름) |
|---|---|---|---|
| 짧은 요소 검사 (지금 판정에 걸림) | 19 | 49 | 1 |
| 낱말 빈도 검사 (꺼 둠: 켜면 더 걸릴 낱말) | 14 | 17 | 0 |

| 요소 검사를 통과한 분해가 나온 길 | 실제 합성어 | 그 밖 (잘못 통과) |
|---|---|---|
| lexicon | 0 | 0 |
| analyzer | 2114 | 31 |
| stats | 810 | 127 |

### dev (규칙을 고른 묶음)

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 넣기 전 (요소 검사만) | 5722 | 1271 | 78 | 888 | 3485 | 0.942 | 0.589 | 0.978 | 0.725 | 0.647 |
| 넣은 뒤 (페이지의 판정: 짧은 요소 검사) | 5722 | 1269 | 55 | 890 | 3508 | 0.959 | 0.588 | 0.985 | 0.729 | 0.658 |
| 낱말 빈도 검사까지 켠 것 (꺼 둠) | 5722 | 1269 | 49 | 890 | 3514 | 0.963 | 0.588 | 0.986 | 0.730 | 0.661 |
| 낱말 빈도 검사만 켠 것 (참고) | 5722 | 1271 | 68 | 888 | 3495 | 0.949 | 0.589 | 0.981 | 0.727 | 0.652 |

뒤 − 전 (95% 구간, 같은 낱말에서 견준 부트스트랩): 정밀도 +0.016 [+0.010, +0.024] · 재현율 -0.001 [-0.002, +0.000] · 특이도 +0.006 [+0.004, +0.009] · F1 +0.004 [+0.002, +0.006] · MCC +0.011 [+0.006, +0.016]

낱말 빈도 검사를 켜면 − 지금 (95% 구간, 같은 낱말에서 견준 부트스트랩): 정밀도 +0.004 [+0.001, +0.008] · 재현율 +0.000 [+0.000, +0.000] · 특이도 +0.002 [+0.001, +0.003] · F1 +0.001 [+0.000, +0.002] · MCC +0.003 [+0.001, +0.005]

| 검사 | 실제 합성어 (잘못 막음) | 합성어가 아닌 낱말 (거름) | 없는 말 (거름) |
|---|---|---|---|
| 짧은 요소 검사 (지금 판정에 걸림) | 2 | 23 | 0 |
| 낱말 빈도 검사 (꺼 둠: 켜면 더 걸릴 낱말) | 0 | 6 | 0 |

| 요소 검사를 통과한 분해가 나온 길 | 실제 합성어 | 그 밖 (잘못 통과) |
|---|---|---|
| lexicon | 0 | 0 |
| analyzer | 966 | 13 |
| stats | 305 | 65 |

### 새로 걸러진 비합성어 (test, 무작위)

| 낱말 | 부류 | 페이지의 분해 | 걸린 검사 |
|---|---|---|---|
| Sedenfaden | pseudo | Sed·en· + Faden | short |
| Nieren | noncompound | Nie + Ren | short |
| Rommel | noncompound | Rom + Mel | short |
| Wendel | noncompound | Wen + Del | short |
| Internet | noncompound | Inter + Net | short |
| Stress | noncompound | Str + Ess | short |
| Formel | noncompound | For + Mel | short |
| Prothese | noncompound | Pro + These | short |
| Wendung | noncompound | Wen + Dung | short |
| Newton | noncompound | New + Ton | short |
| Christus | noncompound | Chris + Tus | short |
| Prinzessin | noncompound | Prinz·es· + Sin | short |

### 새로 막힌 실제 합성어 (test, 무작위)

| 낱말 | 페이지의 분해 | 걸린 검사 |
|---|---|---|
| Siebtel | Sieb + Tel | short |
| Demonstrativpronomen | Demonstrativ + Pro + Nomen | short |
| Bitterspat | Bitter·s· + Pat | short |
| Fliegerass | Flieger + Ass | short |
| Wenfall | Wen + Fall | short |
| Fürsprecher | Für + Sprecher | short |
| Elektrodenpotential | Elektro + Den + Potential | short |
| Fürsorge | Für + Sorge | short |
| Karoass | Karo + Ass | short |
| Bernstein | Ber·n· + Stein | short |
| Wemfall | Wem + Fall | short |
| Kreuzass | Kreuz + Ass | short |

## 14. 파생어·고유명사 검사 (3단계) — 넣기 전과 뒤 (행렬 B, unseen)

분리·비분리 전철이나 접미사를 떼면 별도의 단어 한 개가 남는 낱말은 파생어로, 분석기가 이름으로 아는 낱말은 고유명사로 보아 '합성어 아님'으로 정한다 (사용자가 정한 기준, rule.derived_reason).

### test

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 2단계 판정 (이 검사들을 넣기 전) | 12658 | 2905 | 108 | 1835 | 7810 | 0.964 | 0.613 | 0.986 | 0.749 | 0.681 |
| 고유명사 검사만 | 12658 | 2878 | 106 | 1862 | 7812 | 0.965 | 0.607 | 0.987 | 0.745 | 0.677 |
| 전철 파생: 비분리 전철만 | 12658 | 2904 | 105 | 1836 | 7813 | 0.965 | 0.613 | 0.987 | 0.750 | 0.681 |
| 전철 파생: 분리 전철까지 | 12658 | 2895 | 99 | 1845 | 7819 | 0.967 | 0.611 | 0.988 | 0.749 | 0.681 |
| 접미사 파생 검사만 | 12658 | 2905 | 101 | 1835 | 7817 | 0.966 | 0.613 | 0.987 | 0.750 | 0.682 |
| 모두 켠 것 (페이지의 판정) | 12658 | 2869 | 90 | 1871 | 7828 | 0.970 | 0.605 | 0.989 | 0.745 | 0.679 |

- 고유명사 검사만 − 2단계 (95% 구간): 정밀도 +0.000 [-0.000, +0.001] · 재현율 -0.006 [-0.008, -0.004] · 특이도 +0.000 [+0.000, +0.001] · F1 -0.004 [-0.006, -0.003] · MCC -0.004 [-0.006, -0.002]
- 전철 파생: 비분리 전철만 − 2단계 (95% 구간): 정밀도 +0.001 [-0.000, +0.002] · 재현율 -0.000 [-0.001, +0.000] · 특이도 +0.000 [+0.000, +0.001] · F1 +0.000 [-0.000, +0.001] · MCC +0.001 [-0.000, +0.001]
- 전철 파생: 분리 전철까지 − 2단계 (95% 구간): 정밀도 +0.003 [+0.001, +0.005] · 재현율 -0.002 [-0.003, -0.001] · 특이도 +0.001 [+0.001, +0.002] · F1 -0.001 [-0.002, +0.000] · MCC +0.000 [-0.001, +0.002]
- 접미사 파생 검사만 − 2단계 (95% 구간): 정밀도 +0.002 [+0.001, +0.004] · 재현율 +0.000 [+0.000, +0.000] · 특이도 +0.001 [+0.000, +0.002] · F1 +0.001 [+0.000, +0.001] · MCC +0.002 [+0.000, +0.003]
- 모두 켠 것 (페이지의 판정) − 2단계 (95% 구간): 정밀도 +0.005 [+0.003, +0.008] · 재현율 -0.008 [-0.010, -0.005] · 특이도 +0.002 [+0.001, +0.003] · F1 -0.004 [-0.006, -0.002] · MCC -0.002 [-0.004, +0.001]

| 검사 | 실제 합성어 (잘못 막음) | 합성어가 아닌 낱말 (거름) | 없는 말 (거름) |
|---|---|---|---|
| 고유명사 검사만 | 27 | 2 | 0 |
| 전철 파생: 비분리 전철만 | 1 | 3 | 0 |
| 전철 파생: 분리 전철까지 | 10 | 9 | 0 |
| 접미사 파생 검사만 | 0 | 7 | 0 |
| 모두 켠 것 (페이지의 판정) | 36 | 18 | 0 |

| 이 검사가 '합성어 아님'으로 정한 낱말 (2단계 판정과 무관) | 실제 합성어 | 합성어가 아닌 낱말 | 없는 말 |
|---|---|---|---|
| 고유명사 | 33 | 162 | 0 |
| 전철 파생 | 61 | 342 | 1 |
| 접미사 파생 | 9 | 559 | 0 |

합성어 사전을 따라 파생어 판정을 면한 낱말(입력 전체): {'compound': 8, 'noncompound': 0, 'pseudo': 0}

### dev

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 2단계 판정 (이 검사들을 넣기 전) | 5722 | 1269 | 55 | 890 | 3508 | 0.959 | 0.588 | 0.985 | 0.729 | 0.658 |
| 고유명사 검사만 | 5722 | 1261 | 53 | 898 | 3510 | 0.960 | 0.584 | 0.985 | 0.726 | 0.656 |
| 전철 파생: 비분리 전철만 | 5722 | 1269 | 54 | 890 | 3509 | 0.959 | 0.588 | 0.985 | 0.729 | 0.658 |
| 전철 파생: 분리 전철까지 | 5722 | 1264 | 50 | 895 | 3513 | 0.962 | 0.586 | 0.986 | 0.728 | 0.658 |
| 접미사 파생 검사만 | 5722 | 1267 | 52 | 892 | 3511 | 0.961 | 0.587 | 0.985 | 0.729 | 0.659 |
| 모두 켠 것 (페이지의 판정) | 5722 | 1254 | 45 | 905 | 3518 | 0.965 | 0.581 | 0.987 | 0.725 | 0.657 |

- 고유명사 검사만 − 2단계 (95% 구간): 정밀도 +0.001 [-0.000, +0.004] · 재현율 -0.004 [-0.006, -0.001] · 특이도 +0.001 [+0.000, +0.001] · F1 -0.003 [-0.005, -0.000] · MCC -0.002 [-0.004, +0.001]
- 전철 파생: 비분리 전철만 − 2단계 (95% 구간): 정밀도 +0.001 [+0.000, +0.002] · 재현율 +0.000 [+0.000, +0.000] · 특이도 +0.000 [+0.000, +0.001] · F1 +0.000 [+0.000, +0.001] · MCC +0.001 [+0.000, +0.002]
- 전철 파생: 분리 전철까지 − 2단계 (95% 구간): 정밀도 +0.004 [+0.001, +0.007] · 재현율 -0.002 [-0.004, -0.001] · 특이도 +0.001 [+0.000, +0.003] · F1 -0.001 [-0.003, +0.001] · MCC +0.001 [-0.002, +0.004]
- 접미사 파생 검사만 − 2단계 (95% 구간): 정밀도 +0.002 [-0.000, +0.005] · 재현율 -0.001 [-0.002, +0.000] · 특이도 +0.001 [+0.000, +0.002] · F1 -0.000 [-0.002, +0.001] · MCC +0.001 [-0.001, +0.003]
- 모두 켠 것 (페이지의 판정) − 2단계 (95% 구간): 정밀도 +0.007 [+0.003, +0.011] · 재현율 -0.007 [-0.011, -0.004] · 특이도 +0.003 [+0.001, +0.004] · F1 -0.003 [-0.007, -0.001] · MCC -0.000 [-0.004, +0.003]

| 검사 | 실제 합성어 (잘못 막음) | 합성어가 아닌 낱말 (거름) | 없는 말 (거름) |
|---|---|---|---|
| 고유명사 검사만 | 8 | 2 | 0 |
| 전철 파생: 비분리 전철만 | 0 | 1 | 0 |
| 전철 파생: 분리 전철까지 | 5 | 5 | 0 |
| 접미사 파생 검사만 | 2 | 3 | 0 |
| 모두 켠 것 (페이지의 판정) | 15 | 10 | 0 |

| 이 검사가 '합성어 아님'으로 정한 낱말 (2단계 판정과 무관) | 실제 합성어 | 합성어가 아닌 낱말 | 없는 말 |
|---|---|---|---|
| 고유명사 | 11 | 74 | 0 |
| 전철 파생 | 21 | 149 | 0 |
| 접미사 파생 | 8 | 226 | 1 |

합성어 사전을 따라 파생어 판정을 면한 낱말(입력 전체): {'compound': 3, 'noncompound': 0, 'pseudo': 0}

### 새로 거른 비합성어 (test, 무작위)

| 낱말 | 부류 | 걸린 검사 | 근거 |
|---|---|---|---|
| England | noncompound | proper | 고유명사 |
| Besteck | noncompound | prefix | be- + steck |
| Niederlage | noncompound | prefix | nieder- + lage |
| Darstellung | noncompound | suffix | darstellen + -ung |
| Neuprägung | noncompound | suffix | neuprägen + -ung |
| Fortpflanzung | noncompound | prefix | fort- + pflanzung |
| Heiliger | noncompound | suffix | heilig + -er |
| Fernseher | noncompound | suffix | fernseh + -er |
| Angelsächsisch | noncompound | prefix | an- + gelsächsischen |
| Voraussetzung | noncompound | prefix | vor- + aussetzung |
| Gründung | noncompound | suffix | gründ + -ung |
| Verbrauch | noncompound | prefix | ver- + brauch |
| Niederschlag | noncompound | prefix | nieder- + schlag |
| Abtreibung | noncompound | suffix | abtreiben + -ung |

### 새로 막은 실제 합성어 (test, 무작위)

| 낱말 | 걸린 검사 | 근거 |
|---|---|---|
| Südkorea | proper | 고유명사 |
| Südasien | proper | 고유명사 |
| Südfrankreich | proper | 고유명사 |
| Auerbach | proper | 고유명사 |
| Wiedereinführung | prefix | wieder- + einführung |
| Wiederherstellung | prefix | wieder- + herstellung |
| Rheinland | proper | 고유명사 |
| Niederlande | proper | 고유명사 |
| Europarat | proper | 고유명사 |
| Schweinfurt | proper | 고유명사 |
| Bremerhaven | proper | 고유명사 |
| Niederland | prefix | nieder- + land |
| Frankreich | proper | 고유명사 |
| Talweg | proper | 고유명사 |

## 15. 나눌 자리 찾기 (4단계) — 넣기 전과 뒤 (행렬 B, unseen)

분해기가 나눌 자리를 못 찾은 낱말(단순어 · 미확인 · 말뭉치에 없음)을 가를 수 있는 모든 자리에서 시도해, 조각이 모두 실제 단어이고 핵어가 명사이며 짧은 조각 검사를 통과하는 분해가 있으면 합성어로 본다 (verify/scan.py). 설정값은 dev 에서 골랐다.

### test

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 3단계 판정 (나눌 자리 찾기 넣기 전) | 12658 | 2869 | 90 | 1871 | 7828 | 0.970 | 0.605 | 0.989 | 0.745 | 0.679 |
| 나눌 자리 찾기까지 (4단계 판정) | 12658 | 3860 | 328 | 880 | 7590 | 0.922 | 0.814 | 0.959 | 0.865 | 0.795 |

- 4단계 − 3단계 (95% 구간): 정밀도 -0.048 [-0.055, -0.041] · 재현율 +0.209 [+0.198, +0.220] · 특이도 -0.030 [-0.034, -0.026] · F1 +0.119 [+0.110, +0.128] · MCC +0.116 [+0.106, +0.127]

| 새로 '합성어 맞음'이 된 낱말 | 실제 합성어 | 합성어가 아닌 낱말 | 없는 말 |
|---|---|---|---|
| 말뭉치에 있음 (분석기가 한 단어로 읽음) | 407 | 57 | 0 |
| 말뭉치에 없음 | 584 | 6 | 175 |


### dev (설정을 고른 묶음)

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 3단계 판정 (나눌 자리 찾기 넣기 전) | 5722 | 1254 | 45 | 905 | 3518 | 0.965 | 0.581 | 0.987 | 0.725 | 0.657 |
| 나눌 자리 찾기까지 (4단계 판정) | 5722 | 1755 | 133 | 404 | 3430 | 0.930 | 0.813 | 0.963 | 0.867 | 0.799 |

- 4단계 − 3단계 (95% 구간): 정밀도 -0.036 [-0.046, -0.026] · 재현율 +0.232 [+0.214, +0.249] · 특이도 -0.025 [-0.030, -0.020] · F1 +0.142 [+0.128, +0.155] · MCC +0.142 [+0.126, +0.157]

| 새로 '합성어 맞음'이 된 낱말 | 실제 합성어 | 합성어가 아닌 낱말 | 없는 말 |
|---|---|---|---|
| 말뭉치에 있음 (분석기가 한 단어로 읽음) | 233 | 25 | 0 |
| 말뭉치에 없음 | 268 | 0 | 63 |


### 새로 '합성어 맞음'이 된 실제 합성어 (test, 무작위)

| 낱말 | 분해 | 근거 |
|---|---|---|
| Ablieferungspflicht | Ablieferungs + Pflicht | corpus analyzer |
| Lammfellhandschuh | Lammfell + hand + Schuh | corpus analyzer analyzer |
| Heizdraht | Heiz + Draht | analyzer analyzer |
| Fußballanhängerin | Fuß + ball + Anhängerin | analyzer analyzer analyzer |
| Katalysemechanismus | Katalyse + Mechanismus | corpus analyzer |
| Rotzinkerz | Rot + zink + Erz | analyzer analyzer analyzer |
| Zinngießerwerkstatt | Zinn + gieß·er· + Werkstatt | analyzer analyzer analyzer |
| Abschwellmittel | Abschwell + Mittel | corpus analyzer |
| Strontiummetall | Strontium + Metall | analyzer analyzer |
| Schandblatt | Schand + Blatt | analyzer analyzer |
| Natriumhyperoxid | Natrium + hyper + Oxid | analyzer compounds compounds |
| Hochofenprozess | Hoch + ofen + Prozess | analyzer analyzer analyzer |
| Leichenbeschau | Leichen + Beschau | analyzer compounds |
| Handbremshebel | Hand + brem·s· + Hebel | analyzer analyzer compounds |

### 새로 '합성어 맞음'이 된 합성어 아닌 낱말·없는 말 (test, 전부 238개)

| 낱말 | 부류 | 분해 | 근거 |
|---|---|---|---|
| Abbaoort | pseudo | Abba·o· + Ort | name analyzer |
| Abendsonn | pseudo | Abend + Sonn | analyzer analyzer |
| Abgeordneten | noncompound | Abge + Ordneten | analyzer analyzer |
| Ablasshande | pseudo | Ablass + Hande | analyzer analyzer |
| Abmaegrungskur | pseudo | Abmae + grungs + Kur | analyzer analyzer analyzer |
| Abwehspieler | pseudo | Abweh + Spieler | analyzer analyzer |
| Ackerbofen | pseudo | Ackerb + Ofen | analyzer analyzer |
| Adlerfürn | pseudo | Adler + Fürn | analyzer analyzer |
| Ahnnelore | pseudo | Ahnne + Lore | analyzer name |
| Alkalimetall | noncompound | Alkali + Metall | analyzer analyzer |
| Alltgasrassismus | pseudo | Allt + gas + Rassismus | analyzer analyzer analyzer |
| Almmbraten | pseudo | Almm + Braten | analyzer analyzer |
| Arbeitrniederlegung | pseudo | Arbeitr + nieder + Legung | analyzer analyzer compounds |
| Armbadn | pseudo | Arm + Badn | analyzer analyzer |
| Auegnbelastung | pseudo | Aueg·n· + Belastung | analyzer analyzer |
| Bambuswaln | pseudo | Bambus + Waln | analyzer analyzer |
| Bankschaletr | pseudo | Banks + Chaletr | analyzer analyzer |
| Bariton | noncompound | Bari + Ton | analyzer analyzer |
| Bauywolllaken | pseudo | Bauy + woll + Laken | analyzer analyzer compounds |
| Bedeutunbsverallgemeinerung | pseudo | Bedeut + unbs + Verallgemeinerung | analyzer analyzer analyzer |
| Bedienstete | noncompound | Bedien + Stete | analyzer analyzer |
| Benediktiner | noncompound | Benedikt + Iner | name analyzer |
| Bessarabien | noncompound | Bess + Arabien | analyzer name |
| Bibliothek | noncompound | Biblio + Thek | compounds compounds |
| Bidegast | pseudo | Bide + Gast | analyzer analyzer |
| Bidnungskraft | pseudo | Bidn + ungs + Kraft | analyzer compounds analyzer |
| Bildberichtersttater | pseudo | Bildbericht + erst + Tater | analyzer analyzer analyzer |
| Bildpauer | pseudo | Bildp + Auer | analyzer analyzer |
| Biologie | noncompound | Bio + Logie | analyzer compounds |
| Bionenstachel | pseudo | Bionen + Stachel | analyzer analyzer |
| Blütepblatt | pseudo | Blütep + Blatt | analyzer analyzer |
| Braumpaar | pseudo | Braum + Paar | analyzer analyzer |
| Buchstabe | noncompound | Buch + Stabe | analyzer analyzer |
| Burschen | noncompound | Burs + Chen | analyzer compounds |
| Busenfreun | pseudo | Busen + Freun | analyzer analyzer |
| Dankisrede | pseudo | Dankis + Rede | analyzer analyzer |
| Degeneration | noncompound | Degene + Ration | analyzer analyzer |
| Destillation | noncompound | Destill + Ation | corpus compounds |
| Dorngsträuch | pseudo | Dorng + Sträuch | analyzer analyzer |
| Dreieckshande | pseudo | Drei + ecks + Hande | analyzer analyzer analyzer |
| Drogendeauftragter | pseudo | Drog + ende + Auftragter | analyzer analyzer analyzer |
| Duchverbandsvorsitzender | pseudo | Duch + verbands + Vorsitzender | analyzer analyzer analyzer |
| Dümmhirn | pseudo | Dümm + Hirn | analyzer analyzer |
| Ehemänn | pseudo | Ehe + Männ | analyzer analyzer |
| Einstazverband | pseudo | Einst + Azverband | analyzer analyzer |
| Eknnwort | pseudo | Eknn + Wort | analyzer analyzer |
| Enengrütze | pseudo | Enen + Grütze | name compounds |
| Entfeuchter | noncompound | Ent + Feuchter | analyzer analyzer |
| Enthärtung | noncompound | Ent + Härtung | analyzer corpus |
| Entwicklungsfakter | pseudo | Entwicklungs + Fakter | analyzer analyzer |
| Entwicklungsladn | pseudo | Entwicklungs + Ladn | analyzer analyzer |
| Erdalkalimetall | noncompound | Erd + alkali + Metall | analyzer analyzer analyzer |
| Fabrikation | noncompound | Fabrik + Ation | analyzer compounds |
| Farbbadn | pseudo | Farb + Badn | analyzer analyzer |
| Fermdbestandteil | pseudo | Fer + mdbe + Standteil | analyzer analyzer analyzer |
| Feueralamm | pseudo | Feuera + Lamm | analyzer analyzer |
| Finnazplanung | pseudo | Finn + Azplanung | analyzer analyzer |
| Frauonvertreter | pseudo | Frauon + Vertreter | analyzer analyzer |
| Fußnotönapparat | pseudo | Fußn·o· + Tönapparat | analyzer analyzer |
| Fächausdruck | pseudo | Fäch + Ausdruck | analyzer analyzer |
| Fünfstroland | pseudo | Fünfst + Roland | analyzer name |
| Gammastrahlen | noncompound | Gamma + Strahlen | analyzer analyzer |
| Garetnbau | pseudo | Garetn + Bau | analyzer analyzer |
| Gaschromaographie | pseudo | Gas + chroma·o· + Graphie | analyzer analyzer compounds |
| Gasspecher | pseudo | Gass + Pecher | analyzer analyzer |
| Geburtstgasgeschenk | pseudo | Geburtst + gas + Geschenk | analyzer analyzer analyzer |
| Gebärmutte | pseudo | Gebär + Mutte | analyzer analyzer |
| Geitkegel | pseudo | Geit + Kegel | analyzer analyzer |
| Gemischtwaernhandel | pseudo | Gemischt + waern + Handel | analyzer analyzer analyzer |
| Gemüseladne | pseudo | Gemüse + Ladne | analyzer analyzer |
| Generalvitar | pseudo | General + Vitar | analyzer analyzer |
| Getscherspalte | pseudo | Gets + cher + Spalte | name name analyzer |
| Gleitkomma | noncompound | Gleit + Komma | analyzer analyzer |
| Grachtenrundfahrn | pseudo | Grachten + rund + Fahrn | corpus analyzer analyzer |
| Grießklößchen | noncompound | Grieß + klöß + Chen | compounds analyzer compounds |
| Grundpsrache | pseudo | Grundps + Rache | analyzer analyzer |
| Grundrete | pseudo | Grund + Rete | analyzer analyzer |
| Gusseisn | pseudo | Guss + Eisn | analyzer analyzer |
| Hadnfeuerwaffe | pseudo | Hadn + feuer + Waffe | analyzer analyzer analyzer |
| Halbgeviert | noncompound | Halb + Geviert | analyzer analyzer |
| Hausbesetver | pseudo | Haus + bese + Tver | analyzer analyzer analyzer |
| Hinrkoralle | pseudo | Hinr + Koralle | analyzer analyzer |
| Hochzeitttag | pseudo | Hoch + zeitt + Tag | analyzer analyzer analyzer |
| Hounderbusch | pseudo | Hounder + Busch | corpus analyzer |
| Humanmediin | pseudo | Human + Mediin | analyzer analyzer |
| Hundehalpband | pseudo | Hundeh + alp + Band | analyzer analyzer analyzer |
| Hungertüch | pseudo | Hunger + Tüch | analyzer analyzer |
| Häusordnung | pseudo | Häus + Ordnung | analyzer analyzer |
| Höchmoor | pseudo | Höch + Moor | analyzer analyzer |
| Höchsstand | pseudo | Höchs + Stand | analyzer analyzer |
| Hüftgelenk | noncompound | Hüft + Gelenk | analyzer analyzer |
| Ideologe | noncompound | Ide·o· + Loge | analyzer analyzer |
| Jobcente | pseudo | Job + Cente | analyzer analyzer |
| Justizvollzugyanstalt | pseudo | Justiz + vollzugy + Anstalt | analyzer analyzer analyzer |
| Kampfpazer | pseudo | Kampfp + Azer | analyzer analyzer |
| Kapuziner | noncompound | Kapuz + Iner | analyzer analyzer |
| Kastration | noncompound | Kast + Ration | analyzer analyzer |
| Kernwaffemtechnik | pseudo | Kern + waffem + Technik | analyzer analyzer analyzer |
| Klarinette | noncompound | Klari + Nette | analyzer analyzer |
| Kleister | noncompound | Klei + Ster | analyzer analyzer |
| Klippdachp | pseudo | Klipp + Dachp | analyzer analyzer |
| Komplexvebindung | pseudo | Komplex + vebi·n· + Dung | analyzer analyzer compounds |
| Kondensation | noncompound | Kondens + Ation | compounds compounds |
| Konservenbüche | pseudo | Konserven + Büche | analyzer analyzer |
| Kontakt | noncompound | Kont + Akt | analyzer analyzer |
| Kontamination | noncompound | Kont + amin + Ation | analyzer analyzer compounds |
| Kontraktion | noncompound | Kontr + Aktion | analyzer analyzer |
| Kontrast | noncompound | Kont + Rast | analyzer analyzer |
| Kontrolle | noncompound | Kont + Rolle | analyzer analyzer |
| Kreditkarteynummer | pseudo | Kredit + kartey + Nummer | analyzer analyzer analyzer |
| Kriegsverbercher | pseudo | Kriegs + verber + Cher | analyzer analyzer name |
| Käseglacke | pseudo | Käseg + Lacke | analyzer analyzer |
| Kürissuppe | pseudo | Küris + Suppe | analyzer analyzer |
| Landstreitkräft | pseudo | Land + streit + Kräft | analyzer analyzer analyzer |
| Lautmprecher | pseudo | Laut + mpre + Cher | analyzer analyzer name |
| Lebedwurst | pseudo | Lebed + Wurst | analyzer analyzer |
| Leberdeeneration | pseudo | Leb + erdeene + Ration | analyzer analyzer analyzer |
| Leichemschänder | pseudo | Leichem + Schänder | analyzer compounds |
| Leuchtspur | noncompound | Leucht + Spur | analyzer analyzer |
| Lewiformel | pseudo | Lewi + Formel | analyzer analyzer |
| Lieblingsschritsteller | pseudo | Lieblings + schrits + Teller | analyzer analyzer analyzer |
| Lobpreid | pseudo | Lobp + Reid | analyzer name |
| Löcheleitung | pseudo | Löche + Leitung | analyzer analyzer |
| Magazin | noncompound | Mag + Azin | analyzer analyzer |
| Magtdarm | pseudo | Magt + Darm | analyzer analyzer |
| Malerbänd | pseudo | Maler + Bänd | analyzer analyzer |
| Metallbosteck | pseudo | Metallb + ost + Eck | analyzer analyzer analyzer |
| Mietnolade | pseudo | Mietn·o· + Lade | analyzer analyzer |
| Mietwohung | pseudo | Mietwo + Hung | analyzer name |
| Mindetsspeicherfrist | pseudo | Min + dets + Speicherfrist | analyzer analyzer analyzer |
| Minutegzeiger | pseudo | Minuteg + Zeiger | analyzer analyzer |
| Mistpabel | pseudo | Mistp + Abel | analyzer name |
| Mitternacht | noncompound | Mitter + Nacht | analyzer analyzer |
| Modulation | noncompound | Modul + Ation | analyzer compounds |
| Mooraruch | pseudo | Moora + Ruch | analyzer analyzer |
| Morgengebte | pseudo | Morgen + Gebte | analyzer analyzer |
| Murmeltier | noncompound | Murmel + Tier | analyzer analyzer |
| Mändestanzahl | pseudo | Män + dest + Anzahl | analyzer analyzer analyzer |
| Mänerfuß | pseudo | Män·er· + Fuß | analyzer analyzer |
| Nasemlaut | pseudo | Nasem + Laut | analyzer analyzer |
| Nasennebenhöhle | noncompound | Nasen + neben + Höhle | analyzer analyzer analyzer |
| Neutrneneinfang | pseudo | Neut + rnen + Einfang | analyzer analyzer compounds |
| Niederlegung | noncompound | Nieder + Legung | analyzer compounds |
| Nommerreifen | pseudo | Nomm·er· + Reifen | analyzer analyzer |
| Notneblatt | pseudo | Notne + Blatt | analyzer analyzer |
| Ofenprot | pseudo | Ofenp + Rot | analyzer analyzer |
| Operation | noncompound | Oper + Ation | analyzer compounds |
| Pathologie | noncompound | Path·o· + Logie | compounds compounds |
| Pfangeld | pseudo | Pfan + Geld | compounds analyzer |
| Pfautabue | pseudo | Pfau + Tabue | analyzer analyzer |
| Pflegemutte | pseudo | Pflege + Mutte | analyzer analyzer |
| Philosophie | noncompound | Phil·o· + Sophie | name name |
| Pilzflechte | noncompound | Pilz + Flechte | analyzer analyzer |
| Planetnesystem | pseudo | Planetne + System | analyzer analyzer |
| Plattenpeller | pseudo | Platten + Peller | analyzer analyzer |
| Polizeibeamti | pseudo | Polizeibe + Amti | analyzer analyzer |
| Presssäck | pseudo | Press + Säck | analyzer analyzer |
| Quantor | noncompound | Quan + Tor | analyzer analyzer |
| Raffzähn | pseudo | Raff + Zähn | analyzer analyzer |
| Rainfanr | pseudo | Rain + Fanr | compounds analyzer |
| Raumrtation | pseudo | Raumr + Tation | analyzer analyzer |
| Rechexanlage | pseudo | Rech + exan + Lage | analyzer compounds analyzer |
| Rednenpult | pseudo | Rednen + Pult | analyzer analyzer |
| Rehtsbruch | pseudo | Reht·s· + Bruch | analyzer analyzer |
| Reisäveranstalter | pseudo | Rei + Säveranstalter | analyzer analyzer |
| Republikflüchpling | pseudo | Republik + flüchp + Ling | analyzer analyzer name |
| Rindrpest | pseudo | Rindr + Pest | analyzer analyzer |
| Ruhestfiter | pseudo | Ruhest + Fiter | analyzer analyzer |
| Rändthema | pseudo | Ränd + Thema | analyzer analyzer |
| Sandmturm | pseudo | Sandm + Turm | analyzer analyzer |
| Schachrbett | pseudo | Schachr + Bett | analyzer analyzer |
| Schiffbarkaitsgrenze | pseudo | Schiffbar + kait·s· + Grenze | analyzer analyzer analyzer |
| Schlagwört | pseudo | Schlag + Wört | analyzer analyzer |
| Schlüsselkidn | pseudo | Schlüssel + Kidn | analyzer analyzer |
| Schneeballsysten | pseudo | Schnee + ballsy + Sten | analyzer analyzer name |
| Schottladn | pseudo | Schott + Ladn | analyzer analyzer |
| Schubkräft | pseudo | Schub + Kräft | analyzer analyzer |
| Schulzeugns | pseudo | Schul + Zeugns | analyzer analyzer |
| Schwabenladn | pseudo | Schwaben + Ladn | analyzer analyzer |
| Seersalz | pseudo | Seer + Salz | analyzer analyzer |
| Sehsonn | pseudo | Seh + Sonn | analyzer analyzer |
| Sensation | noncompound | Sens + Ation | analyzer compounds |
| Sesseleiste | pseudo | Sesse + Leiste | analyzer analyzer |
| Singulärwert | noncompound | Singulär + Wert | analyzer analyzer |
| Sitzredakter | pseudo | Sitz + red + Akter | analyzer analyzer analyzer |
| Sjammtischdimension | pseudo | Sjammtisch + Dimension | analyzer analyzer |
| Softwaerentwicklungsprozess | pseudo | Soft + waer + Entwicklungsprozess | compounds analyzer analyzer |
| Sommerabond | pseudo | Sommera + Bond | analyzer name |
| Sonnnestrahl | pseudo | Sonnne + Strahl | analyzer analyzer |
| Speicher | noncompound | Spei + Cher | analyzer name |
| Speirepilz | pseudo | Speire + Pilz | analyzer analyzer |
| Speirwerfer | pseudo | Speir + Werfer | analyzer analyzer |
| Sportelrherz | pseudo | Spor + telr + Herz | analyzer analyzer analyzer |
| Sprachapruf | pseudo | Sprach + Apruf | analyzer analyzer |
| Sprochlehre | pseudo | Sproch + Lehre | analyzer analyzer |
| Stadtlebne | pseudo | Stadt + Lebne | analyzer analyzer |
| Stofftreislauf | pseudo | Stofft + rei·s· + Lauf | analyzer analyzer analyzer |
| Straßenkidn | pseudo | Straßen + Kidn | analyzer analyzer |
| Stresalz | pseudo | Stre + Salz | analyzer analyzer |
| Supraleiter | noncompound | Supra + Leiter | compounds analyzer |
| Säidenstraße | pseudo | Säiden + Straße | analyzer analyzer |
| Säunetier | pseudo | Säune + Tier | analyzer analyzer |
| Technologie | noncompound | Techno + Logie | analyzer compounds |
| Teilzuitstelle | pseudo | Teil + zuit + Stelle | analyzer analyzer analyzer |
| Telegraphie | noncompound | Tele + Graphie | analyzer compounds |
| Telephon | noncompound | Tele + Phon | analyzer compounds |
| Teleskop | noncompound | Tele + Skop | analyzer compounds |
| Temperatuänderung | pseudo | Tempera + Tuänderung | corpus analyzer |
| Tonatube | pseudo | Tona + Tube | analyzer analyzer |
| Vakuumröhren | noncompound | Vakuum + Röhren | analyzer analyzer |
| Verkaufstaum | pseudo | Verkauf + Staum | analyzer analyzer |
| Vielilebchen | pseudo | Vieli + leb + Chen | analyzer analyzer compounds |
| Visitation | noncompound | Visit + Ation | analyzer compounds |
| Vorgangspassi | pseudo | Vor + gangs + Passi | analyzer analyzer analyzer |
| Vorsitzende | noncompound | Vor + Sitzende | analyzer analyzer |
| Vorsitzender | noncompound | Vor + Sitzender | analyzer analyzer |
| Vrennlinie | pseudo | Vrenn + Linie | analyzer analyzer |
| Wachdkerze | pseudo | Wachd + Kerze | analyzer analyzer |
| Wasseaufnahme | pseudo | Wasse + Aufnahme | analyzer analyzer |
| Wassegas | pseudo | Wasse + Gas | analyzer analyzer |
| Wassekanister | pseudo | Wasse + Kanister | analyzer analyzer |
| Wasservorkommne | pseudo | Wasser + vor + Kommne | analyzer analyzer analyzer |
| Weichen | noncompound | Wei + Chen | analyzer compounds |
| Weihnacht | noncompound | Weih + Nacht | analyzer analyzer |
| Weihnachten | noncompound | Weih + Nachten | analyzer analyzer |
| Wertberiff | pseudo | Wertbe + Riff | analyzer compounds |
| Wichteln | noncompound | Wich + Teln | analyzer analyzer |
| Wäschoständer | pseudo | Wäsch·o· + Ständer | analyzer analyzer |
| Wörtsache | pseudo | Wört + Sache | analyzer analyzer |
| Zahlnesystem | pseudo | Zahlne + System | analyzer analyzer |
| Zahlnetheorie | pseudo | Zahlne + Theorie | analyzer analyzer |
| Zehntscheun | pseudo | Zehnt + Scheun | analyzer analyzer |
| Zentrifuge | noncompound | Zentri + Fuge | analyzer analyzer |
| Zidnlegierung | pseudo | Zidn + Legierung | compounds analyzer |
| Zivilisation | noncompound | Zivilis + Ation | analyzer compounds |
| Zuitroman | pseudo | Zuit + Roman | analyzer analyzer |
| Zusämmenspiel | pseudo | Zusä + mmen + Spiel | analyzer analyzer analyzer |
| Zwischen | noncompound | Zwis + Chen | compounds compounds |

## 16. 철자 검사 (5단계) — 넣기 전과 뒤 (행렬 B, unseen)

'합성어 맞음'이 될 낱말이 말뭉치에도 합성어 사전에도 없고, 글자 하나만 고치면(바꾸기 · 빼기 · 넣기 · 자리 바꾸기) 말뭉치에 있는 낱말이 되면 오타로 보고 '합성어 맞음'을 주지 않는다 (사용자가 정한 기준, rule.typo_reason · verify/typo.py). 끝 글자를 빼거나 붙여 닿는 이웃은 어미만 다른 꼴(굴절형)이 아닐 때만 센다. 문턱과 적용할 길은 dev 에서 골랐다(select_typo.py).

### test

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 4단계 판정 (철자 검사 넣기 전) | 12658 | 3860 | 328 | 880 | 7590 | 0.922 | 0.814 | 0.959 | 0.865 | 0.795 |
| 페이지의 값: 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.0 | 12658 | 3839 | 189 | 901 | 7729 | 0.953 | 0.810 | 0.976 | 0.876 | 0.817 |
| 끝 글자 이웃은 세지 않음 (나눌 자리 찾기만 · ≥ 1.0) | 12658 | 3840 | 199 | 900 | 7719 | 0.951 | 0.810 | 0.975 | 0.875 | 0.815 |
| 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.5 | 12658 | 3852 | 219 | 888 | 7699 | 0.946 | 0.813 | 0.972 | 0.874 | 0.813 |
| 나눌 자리 찾기만 · 이웃 빈도 ≥ 2.0 | 12658 | 3854 | 243 | 886 | 7675 | 0.941 | 0.813 | 0.969 | 0.872 | 0.809 |
| 모든 길 · 이웃 빈도 ≥ 1.0 | 12658 | 3750 | 178 | 990 | 7740 | 0.955 | 0.791 | 0.978 | 0.865 | 0.804 |
| 모든 길 · 이웃 빈도 ≥ 2.0 (처음 제안한 값) | 12658 | 3824 | 238 | 916 | 7680 | 0.941 | 0.807 | 0.970 | 0.869 | 0.805 |

- 5단계 − 4단계 (95% 구간): 정밀도 +0.031 [+0.027, +0.037] · 재현율 -0.004 [-0.006, -0.003] · 특이도 +0.018 [+0.015, +0.021] · F1 +0.011 [+0.009, +0.014] · MCC +0.022 [+0.017, +0.026]

| 철자 검사가 막는 낱말 (4단계는 통과) | 실제 합성어 (잘못 막음) | 합성어가 아닌 낱말 (거름) | 없는 말 (거름) |
|---|---|---|---|
| 페이지의 값: 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.0 | 21 | 1 | 138 |
| 끝 글자 이웃은 세지 않음 (나눌 자리 찾기만 · ≥ 1.0) | 20 | 1 | 128 |
| 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.5 | 8 | 0 | 109 |
| 나눌 자리 찾기만 · 이웃 빈도 ≥ 2.0 | 6 | 0 | 85 |
| 모든 길 · 이웃 빈도 ≥ 1.0 | 110 | 5 | 145 |
| 모든 길 · 이웃 빈도 ≥ 2.0 (처음 제안한 값) | 36 | 1 | 89 |

- '합성어 맞음'을 받은 없는 말: 186개 → 48개 (없는 말 4107개 중)
- 판정은 '합성어 맞음' 그대로이고 화면에 안내만 붙는 낱말 (글자 하나만 다른 낱말이 말뭉치에 있음, 빈도 지수 2.0 이상): 실제 합성어 30 · 합성어가 아닌 낱말 1 · 없는 말 4


### dev (설정을 고른 묶음)

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 4단계 판정 (철자 검사 넣기 전) | 5722 | 1755 | 133 | 404 | 3430 | 0.930 | 0.813 | 0.963 | 0.867 | 0.799 |
| 페이지의 값: 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.0 | 5722 | 1749 | 78 | 410 | 3485 | 0.957 | 0.810 | 0.978 | 0.878 | 0.820 |
| 끝 글자 이웃은 세지 않음 (나눌 자리 찾기만 · ≥ 1.0) | 5722 | 1749 | 78 | 410 | 3485 | 0.957 | 0.810 | 0.978 | 0.878 | 0.820 |
| 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.5 | 5722 | 1752 | 89 | 407 | 3474 | 0.952 | 0.811 | 0.975 | 0.876 | 0.816 |
| 나눌 자리 찾기만 · 이웃 빈도 ≥ 2.0 | 5722 | 1754 | 99 | 405 | 3464 | 0.947 | 0.812 | 0.972 | 0.874 | 0.813 |
| 모든 길 · 이웃 빈도 ≥ 1.0 | 5722 | 1711 | 73 | 448 | 3490 | 0.959 | 0.792 | 0.980 | 0.868 | 0.808 |
| 모든 길 · 이웃 빈도 ≥ 2.0 (처음 제안한 값) | 5722 | 1742 | 96 | 417 | 3467 | 0.948 | 0.807 | 0.973 | 0.872 | 0.810 |

- 5단계 − 4단계 (95% 구간): 정밀도 +0.028 [+0.021, +0.035] · 재현율 -0.003 [-0.005, -0.001] · 특이도 +0.015 [+0.011, +0.020] · F1 +0.010 [+0.007, +0.014] · MCC +0.020 [+0.014, +0.026]

| 철자 검사가 막는 낱말 (4단계는 통과) | 실제 합성어 (잘못 막음) | 합성어가 아닌 낱말 (거름) | 없는 말 (거름) |
|---|---|---|---|
| 페이지의 값: 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.0 | 6 | 0 | 55 |
| 끝 글자 이웃은 세지 않음 (나눌 자리 찾기만 · ≥ 1.0) | 6 | 0 | 55 |
| 나눌 자리 찾기만 · 이웃 빈도 ≥ 1.5 | 3 | 0 | 44 |
| 나눌 자리 찾기만 · 이웃 빈도 ≥ 2.0 | 1 | 0 | 34 |
| 모든 길 · 이웃 빈도 ≥ 1.0 | 44 | 4 | 56 |
| 모든 길 · 이웃 빈도 ≥ 2.0 (처음 제안한 값) | 13 | 2 | 35 |

- '합성어 맞음'을 받은 없는 말: 64개 → 9개 (없는 말 1893개 중)
- 판정은 '합성어 맞음' 그대로이고 화면에 안내만 붙는 낱말 (글자 하나만 다른 낱말이 말뭉치에 있음, 빈도 지수 2.0 이상): 실제 합성어 12 · 합성어가 아닌 낱말 2 · 없는 말 1


### 새로 막은 실제 합성어 (test, 전부 21개)

| 낱말 | 분해 | 글자 하나만 다른 말뭉치 낱말 (빈도 지수) | 편집 |
|---|---|---|---|
| Albertaner | Alber + Taner | albertiner (1.28) | sub |
| Aschlauch | Asch + Lauch | schlauch (3.71) | del |
| Braunerz | Braun + Erz | brauners (1.43) | sub |
| Durchschlagsspannung | Durch + schlag·s· + Spannung | durchschlagspannung (1.02) | del |
| Erdwolf | Erd + Wolf | erdolf (2.31) | del |
| Flitzkacke | Flitz + Kacke | flitzekacke (1.21) | ins |
| Färbmittel | Färb + Mittel | färbemittel (2.08) | ins |
| Gespenstschrecke | Gespenst + Schrecke | gespenstschrecken (1.08) | ins |
| Habtachtstellung | Habt + acht + Stellung | habachtstellung (1.28) | del |
| Hausbesetzerin | Haus + Besetzerin | hausbesitzerin (2.1) | sub |
| Hilfswilliger | Hilfs + will + Iger | hilfswilligen (1.2) | sub |
| Kragstein | Krag + Stein | fragstein (1.06) | sub |
| Lokomotivführerin | Lokomotiv + Führerin | lokomotivführern (1.15) | del |
| Schandblatt | Schand + Blatt | schundblatt (1.92) | sub |
| Schwerstverbrechen | Schwerst + Verbrechen | schwerstverbrecher (1.2) | sub |
| Schwerstverletzter | Schwers + tver + Letzter | schwerstverletzten (1.43) | sub |
| Spagettieis | Spagetti + Eis | spaghettieis (1.42) | ins |
| Tagestouristin | Tages + Touristin | tagestouristen (1.95) | sub |
| Triefnase | Trief + Nase | triefnass (1.21) | sub |
| Untertagbau | Unter + tag + Bau | untertagebau (1.45) | ins |
| Wesfall | Wes + Fall | wegfall (3.59) | sub |

### 새로 거른 합성어 아닌 낱말 (test, 전부 1개)

| 낱말 | 분해 | 글자 하나만 다른 말뭉치 낱말 (빈도 지수) | 편집 |
|---|---|---|---|
| Entfeuchter | Ent + Feuchter | entfeuchten (1.18) | sub |

### 새로 거른 없는 말 (test, 무작위)

| 낱말 | 분해 | 글자 하나만 다른 말뭉치 낱말 (빈도 지수) | 편집 |
|---|---|---|---|
| Sehsonn | Seh + Sonn | sehsinn (1.82) | sub |
| Bidegast | Bide + Gast | badegast (2.22) | sub |
| Nommerreifen | Nomm·er· + Reifen | sommerreifen (2.87) | sub |
| Tonatube | Tona + Tube | tontaube (1.03) | swap |
| Komplexvebindung | Komplex + vebi·n· + Dung | komplexverbindung (1.08) | ins |
| Gusseisn | Guss + Eisn | gusseisen (3.01) | ins |
| Schwabenladn | Schwaben + Ladn | schwabenland (2.64) | swap |
| Almmbraten | Almm + Braten | lammbraten (1.68) | swap |
| Schneeballsysten | Schnee + ballsy + Sten | schneeballsystem (2.55) | sub |
| Schachrbett | Schachr + Bett | schachbrett (2.73) | swap |
| Ackerbofen | Ackerb + Ofen | ackerboden (2.21) | sub |
| Speirwerfer | Speir + Werfer | speerwerfer (2.1) | sub |
| Bankschaletr | Banks + Chaletr | bankschalter (1.91) | swap |
| Schlüsselkidn | Schlüssel + Kidn | schlüsselkind (1.39) | swap |

### 철자 검사를 넣고도 '합성어 맞음'인 없는 말 (test, 무작위)

| 낱말 | 분해 | 분해가 나온 길 | 화면의 안내 |
|---|---|---|---|
| Europrat | Europ + Rat | stats | europarat |
| Drogendeauftragter | Drog + ende + Auftragter | scan | – |
| Kernwaffemtechnik | Kern + waffem + Technik | scan | – |
| Nasemlaut | Nasem + Laut | scan | – |
| Sprachapruf | Sprach + Apruf | scan | – |
| Leberdeeneration | Leb + erdeene + Ration | scan | – |
| Pfautabue | Pfau + Tabue | scan | – |
| Löcheleitung | Löche + Leitung | scan | – |
| Sjammtischdimension | Sjammtisch + Dimension | scan | – |
| Entwicklungsfakter | Entwicklungs + Fakter | scan | – |
| Sesseleiste | Sesse + Leiste | scan | – |
| Bionenstachel | Bionen + Stachel | scan | – |
| Klippdachp | Klipp + Dachp | scan | – |
| Malerbänd | Maler + Bänd | scan | – |

## 17. 사전 조회 (6단계) — 넣기 전과 뒤 (행렬 B, unseen)

낱말이 독일어판 Wiktionary 의 표제어(또는 그 격 · 수 굴절형)이면 사전이 적어 둔 두 가지를 더 본다 (rule.lookup_reason · verify/wikt.py). ① 어원란이 차용어(entlehnt · Lehnwort …)라고 적었으면 '합성어 아님'(외래어). ② 나눈 자리가 사전의 음절 경계가 아니면 음절 경계에서만 다시 나눠 보고, 그래도 통과하는 분해가 없으면 '합성어 아님'. 합성어 사전에 통째로 있는 낱말에는 걸지 않는다. 어느 표지를 쓸지는 dev 에서 골랐다(select_lookup.py). 정답을 만드는 데 쓴 칸(morph_type · 표제어 목록)은 읽지 않지만, 같은 사전에서 온 정보이고 표제어에만 작동한다.

### test

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 5단계 판정 (사전 조회 넣기 전) | 12658 | 3839 | 189 | 901 | 7729 | 0.953 | 0.810 | 0.976 | 0.876 | 0.817 |
| 페이지의 값: 차용 표지(좁게) + 음절 경계 | 12658 | 3836 | 146 | 904 | 7772 | 0.963 | 0.809 | 0.982 | 0.880 | 0.824 |
| 차용 표지만 (좁게) | 12658 | 3838 | 156 | 902 | 7762 | 0.961 | 0.810 | 0.980 | 0.879 | 0.823 |
| 음절 경계만 | 12658 | 3837 | 167 | 903 | 7751 | 0.958 | 0.809 | 0.979 | 0.878 | 0.821 |
| 차용 표지 넓게 + 음절 경계 | 12658 | 3831 | 139 | 909 | 7779 | 0.965 | 0.808 | 0.982 | 0.880 | 0.825 |

- 지금 − 5단계 (95% 구간): 정밀도 +0.010 [+0.007, +0.013] · 재현율 -0.001 [-0.002, +0.000] · 특이도 +0.005 [+0.004, +0.007] · F1 +0.004 [+0.003, +0.005] · MCC +0.007 [+0.005, +0.010]

| 사전 조회가 막는 낱말 (5단계는 통과) | 실제 합성어 (잘못 막음) | 합성어가 아닌 낱말 (거름) | 없는 말 (거름) |
|---|---|---|---|
| 페이지의 값: 차용 표지(좁게) + 음절 경계 | 3 | 43 | 0 |
| 차용 표지만 (좁게) | 1 | 33 | 0 |
| 음절 경계만 | 2 | 22 | 0 |
| 차용 표지 넓게 + 음절 경계 | 8 | 50 | 0 |

| 걸린 까닭 (페이지의 값) | 실제 합성어 | 합성어가 아닌 낱말 | 없는 말 |
|---|---|---|---|
| 어원란이 차용어라고 적음 | 1 | 33 | 0 |
| 나눈 자리가 음절 경계가 아님 | 2 | 10 | 0 |

| 입력 부류 | 낱말 수 | 사전 표제어(굴절형 포함) | 그 가운데 5단계에서 '합성어 맞음' |
|---|---|---|---|
| compound | 4740 | 647 | 490 |
| noncompound | 3811 | 3205 | 86 |
| pseudo | 4107 | 0 | 0 |

- 음절 경계에서 다시 나눠 '합성어 맞음'을 지킨 낱말: 실제 합성어 6 · 합성어가 아닌 낱말 2 · 없는 말 0
- 원래 통과하지 못하던 낱말인데 까닭이 '외래어'로 바뀐 것(판정은 그대로 음성): 실제 합성어 2 · 합성어가 아닌 낱말 668 · 없는 말 0
- 사전 조회를 넣고도 '합성어 맞음'인 합성어 아닌 낱말: 98개


### dev (설정을 고른 묶음)

| 판정 | n | TP | FP | FN | TN | 정밀도 | 재현율 | 특이도 | F1 | MCC |
|---|---|---|---|---|---|---|---|---|---|---|
| 5단계 판정 (사전 조회 넣기 전) | 5722 | 1749 | 78 | 410 | 3485 | 0.957 | 0.810 | 0.978 | 0.878 | 0.820 |
| 페이지의 값: 차용 표지(좁게) + 음절 경계 | 5722 | 1749 | 62 | 410 | 3501 | 0.966 | 0.810 | 0.983 | 0.881 | 0.826 |
| 차용 표지만 (좁게) | 5722 | 1749 | 68 | 410 | 3495 | 0.963 | 0.810 | 0.981 | 0.880 | 0.824 |
| 음절 경계만 | 5722 | 1749 | 70 | 410 | 3493 | 0.962 | 0.810 | 0.980 | 0.879 | 0.823 |
| 차용 표지 넓게 + 음절 경계 | 5722 | 1747 | 60 | 412 | 3503 | 0.967 | 0.809 | 0.983 | 0.881 | 0.826 |

- 지금 − 5단계 (95% 구간): 정밀도 +0.009 [+0.005, +0.013] · 재현율 +0.000 [+0.000, +0.000] · 특이도 +0.004 [+0.003, +0.007] · F1 +0.004 [+0.002, +0.005] · MCC +0.007 [+0.004, +0.010]

| 사전 조회가 막는 낱말 (5단계는 통과) | 실제 합성어 (잘못 막음) | 합성어가 아닌 낱말 (거름) | 없는 말 (거름) |
|---|---|---|---|
| 페이지의 값: 차용 표지(좁게) + 음절 경계 | 0 | 16 | 0 |
| 차용 표지만 (좁게) | 0 | 10 | 0 |
| 음절 경계만 | 0 | 8 | 0 |
| 차용 표지 넓게 + 음절 경계 | 2 | 18 | 0 |

| 걸린 까닭 (페이지의 값) | 실제 합성어 | 합성어가 아닌 낱말 | 없는 말 |
|---|---|---|---|
| 어원란이 차용어라고 적음 | 0 | 10 | 0 |
| 나눈 자리가 음절 경계가 아님 | 0 | 6 | 0 |

| 입력 부류 | 낱말 수 | 사전 표제어(굴절형 포함) | 그 가운데 5단계에서 '합성어 맞음' |
|---|---|---|---|
| compound | 2159 | 290 | 207 |
| noncompound | 1670 | 1411 | 38 |
| pseudo | 1893 | 0 | 0 |

- 음절 경계에서 다시 나눠 '합성어 맞음'을 지킨 낱말: 실제 합성어 2 · 합성어가 아닌 낱말 0 · 없는 말 0
- 원래 통과하지 못하던 낱말인데 까닭이 '외래어'로 바뀐 것(판정은 그대로 음성): 실제 합성어 1 · 합성어가 아닌 낱말 308 · 없는 말 0
- 사전 조회를 넣고도 '합성어 맞음'인 합성어 아닌 낱말: 53개


### 새로 막은 실제 합성어 (test, 전부 3개)

| 낱말 | 분해 | 걸린 까닭 | 사전의 음절 나눔 |
|---|---|---|---|
| Eileiter | Eil + Eiter | 나눈 자리가 음절 경계가 아님 | Ei·lei·ter |
| Freibeuter | Frei + Beuter | 어원란이 차용어라고 적음 | Frei·beu·ter |
| Weltverbesserer | Welt + verb + Esserer | 나눈 자리가 음절 경계가 아님 | Welt·ver·bes·se·rer |

### 새로 거른 합성어 아닌 낱말 · 없는 말 (test, 전부 43개)

| 낱말 | 부류 | 분해 | 걸린 까닭 | 사전의 음절 나눔 |
|---|---|---|---|---|
| Aquamarin | noncompound | Aqua + Marin | 어원란이 차용어라고 적음 | Aqua·ma·rin |
| Ballast | noncompound | Ball + Ast | 어원란이 차용어라고 적음 | Bal·last |
| Bariton | noncompound | Bari + Ton | 어원란이 차용어라고 적음 | Ba·ri·ton |
| Bedienstete | noncompound | Bedien + Stete | 나눈 자리가 음절 경계가 아님 | Be·diens·te·te |
| Benediktiner | noncompound | Benedikt + Iner | 나눈 자리가 음절 경계가 아님 | Be·ne·dik·ti·ner |
| Bestseller | noncompound | Best·s· + Eller | 어원란이 차용어라고 적음 | Best·sel·ler |
| Dattel | noncompound | Dat + Tel | 어원란이 차용어라고 적음 | Dat·tel |
| Fabrikation | noncompound | Fabrik + Ation | 나눈 자리가 음절 경계가 아님 | Fa·b·ri·ka·ti·on |
| Generation | noncompound | Gen·e· + Ration | 어원란이 차용어라고 적음 | Ge·ne·ra·ti·on |
| Holunder | noncompound | Hol + Under | 나눈 자리가 음절 경계가 아님 | Ho·lun·der |
| Ideologe | noncompound | Ide·o· + Loge | 어원란이 차용어라고 적음 | Ideo·lo·ge |
| Interessen | noncompound | Inter + Essen | 어원란이 차용어라고 적음 | – |
| Kapuziner | noncompound | Kapuz + Iner | 어원란이 차용어라고 적음 | Ka·pu·zi·ner |
| Klarinette | noncompound | Klari + Nette | 어원란이 차용어라고 적음 | Kla·ri·net·te |
| Kleister | noncompound | Klei + Ster | 나눈 자리가 음절 경계가 아님 | Kleis·ter |
| Kloster | noncompound | Klo + Ster | 어원란이 차용어라고 적음 | Klos·ter |
| Kommunion | noncompound | komm + Union | 어원란이 차용어라고 적음 | Kom·mu·ni·on |
| Konsumenten | noncompound | Konsum + Enten | 어원란이 차용어라고 적음 | – |
| Kontakt | noncompound | Kont + Akt | 어원란이 차용어라고 적음 | Kon·takt |
| Kontamination | noncompound | Kont + amin + Ation | 어원란이 차용어라고 적음 | Kon·ta·mi·na·ti·on |
| Kontraktion | noncompound | Kontr + Aktion | 어원란이 차용어라고 적음 | Kon·trak·ti·on |
| Kontrolle | noncompound | Kont + Rolle | 어원란이 차용어라고 적음 | Kon·t·rol·le |
| Kranich | noncompound | Kran + Ich | 나눈 자리가 음절 경계가 아님 | Kra·nich |
| Legende | noncompound | Leg + Ende | 어원란이 차용어라고 적음 | Le·gen·de |
| Magazin | noncompound | Mag + Azin | 나눈 자리가 음절 경계가 아님 | Ma·ga·zin |
| Marionette | noncompound | Mario + Nette | 어원란이 차용어라고 적음 | Ma·ri·o·net·te |
| Modulation | noncompound | Modul + Ation | 나눈 자리가 음절 경계가 아님 | Mo·du·la·ti·on |
| Monopol | noncompound | Mono + Pol | 어원란이 차용어라고 적음 | Mo·no·pol |
| Operation | noncompound | Oper + Ation | 어원란이 차용어라고 적음 | Ope·ra·ti·on |
| Pathologie | noncompound | Path·o· + Logie | 어원란이 차용어라고 적음 | Pa·tho·lo·gie |
| Philosophie | noncompound | Phil·o· + Sophie | 어원란이 차용어라고 적음 | Phi·lo·so·phie |
| Quadrat | noncompound | Quad + Rat | 어원란이 차용어라고 적음 | Qua·d·rat |
| Redakteur | noncompound | Red + Akteur | 어원란이 차용어라고 적음 | Re·dak·teur |
| Schokolade | noncompound | Schoko + Lade | 어원란이 차용어라고 적음 | Scho·ko·la·de |
| Sensation | noncompound | Sens + Ation | 어원란이 차용어라고 적음 | Sen·sa·ti·on |
| Speicher | noncompound | Spei + Cher | 어원란이 차용어라고 적음 | Spei·cher |
| Studenten | noncompound | Stud + Enten | 어원란이 차용어라고 적음 | – |
| Teleskop | noncompound | Tele + Skop | 어원란이 차용어라고 적음 | Te·le·s·kop |
| Transport | noncompound | Trans + Port | 어원란이 차용어라고 적음 | Trans·port |
| Uniform | noncompound | Uni + Form | 어원란이 차용어라고 적음 | Uni·form |
| Zentrifuge | noncompound | Zentri + Fuge | 어원란이 차용어라고 적음 | Zen·t·ri·fu·ge |
| Zinnober | noncompound | Zinn + Ober | 나눈 자리가 음절 경계가 아님 | Zin·no·ber |
| Zivilisation | noncompound | Zivilis + Ation | 나눈 자리가 음절 경계가 아님 | Zi·vi·li·sa·ti·on |

### 음절 경계에서 다시 나눈 낱말 (test, 전부 8개)

| 낱말 | 부류 | 처음 분해 | 다시 나눈 분해 | 사전의 음절 나눔 |
|---|---|---|---|---|
| Brechungsindex | compound | Brech + ungs + Index | Brechungs + Index | Bre·chungs·in·dex |
| Eiderente | compound | Eide + Rente | Eider + Ente | Ei·der·en·te |
| Fallensteller | compound | Fallens + Teller | Fallen + Steller | Fal·len·stel·ler |
| Magellanstraße | compound | Mag + ellan + Straße | Magellan + Straße | Ma·gel·lan·stra·ße |
| Schriftsteller | compound | Schrift + Teller | Schrift + Steller | Schrift·stel·ler |
| Teenager | compound | Tee + Nager | Teen + Ager | Teen·ager |
| Vorsitzende | noncompound | Vor + sitz + Ende | Vor + Sitzende | Vor·sit·zen·de |
| Vorsitzender | noncompound | Vor + sitz + Ender | Vor + Sitzender | Vor·sit·zen·der |

### 사전 조회를 넣고도 '합성어 맞음'인 합성어 아닌 낱말 (test, 무작위)

| 낱말 | 분해 | 분해가 나온 길 | 사전 표제어인가 |
|---|---|---|---|
| Rücktritt | Rück + Tritt | stats | 예 |
| Stegreif | Steg + Reif | analyzer | 예 |
| Mitternacht | Mitter + Nacht | scan | 예 |
| Wichteln | Wich + Teln | scan | 예 |
| Malstift | Mal + Stift | analyzer | 아니오 |
| Gleitkomma | Gleit + Komma | scan | 아니오 |
| Rechtschreiben | Recht + Schreiben | analyzer | 예 |
| Altware | Alt + Ware | stats | 아니오 |
| Zwischen | Zwis + Chen | scan | 아니오 |
| Telephon | Tele + Phon | scan | 아니오 |
| Gegenstand | Gegen + Stand | stats | 예 |
| Rasterkraft | Raster + Kraft | analyzer | 아니오 |
| Buchstabe | Buch + Stabe | scan | 예 |
| Mutterseele | Mutter + Seele | analyzer | 아니오 |
| Falkland | Falk + Land | stats | 아니오 |
| Kontrast | Kont + Rast | scan | 예 |
| Gammastrahlen | Gamma + Strahlen | scan | 아니오 |
| Doppellaut | Doppel + laut | analyzer | 아니오 |
| Biologie | Bio + Logie | scan | 예 |
| Supraleiter | Supra + Leiter | scan | 예 |
