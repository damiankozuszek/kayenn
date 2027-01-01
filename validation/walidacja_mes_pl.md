# KAYENN – walidacja modułu obliczeniowego (MES) i wymiarowania

1.01.2027 · Damian Kożuszek

## Cel i metoda

Dokument sprawdza moduł Obliczenia programu KAYENN 0.5.2: statykę, stateczność, drgania, analizy nieliniowe, zbocza, przepływ wody i ciepła, wymiarowanie betonu, stali i drewna oraz symulację wiatru i śniegu. Każdy przykład policzono dwa razy: ręcznie i programem.

1. **Strona ręczna idzie inną drogą niż program.** Zamiast metody elementów skończonych: równanie trzech momentów, metoda przemieszczeń i sił, szeregi Naviera i Fouriera, całkowanie równania różniczkowego, metoda Ritza, metoda kinematyczna nośności granicznej, spirala logarytmiczna dla zbocza, przekształcenie konforemne dla filtracji, a przy wymiarowaniu wzory norm zapisane od początku. Skrypty w tym folderze nie korzystają po tej stronie z żadnej funkcji programu.
2. **Strona programu** to te same funkcje, których używa okno Obliczenia: model, siatka, rozwiązanie i moduły wymiarowania.
3. **Tolerancję przyjęto przed porównaniem**, osobno dla każdej wielkości: ok. 0,1–1 % tam, gdzie obie strony rozwiązują to samo zadanie, 2–5 % tam, gdzie wynik zależy od siatki albo strona ręczna jest oszacowaniem, 25 % dla porównania symulacji opływu z normą. Gdy różnica wychodziła większa, szukano przyczyny, a nie zwiększano tolerancji.
4. Jednostki: m, kN, kPa, jeśli nie podano inaczej. Wartości normowe wg norm PN-EN z polskimi załącznikami krajowymi.

**Błędy znalezione podczas walidacji i poprawione w programie:**

- Szerokość rysy płyty: naprężenie w stali liczono na średnim poziomie obu warstw prętów, a nie tej, która przecina rysę. Rysa wychodziła o ok. 7 % za mała (przykład K1).
- Słup z przekroju bisymetrycznego: smukłość wyboczenia skrętnego mieszano z wyboczeniem giętnym względem osi mocniejszej i sprawdzano je krzywą osi słabszej. Wykorzystanie wychodziło do ok. 8 % za duże, czyli po stronie bezpiecznej (przykład M2).

## Podsumowanie

Przykładów: 48, porównań: 148, poza tolerancją: 3. W tabeli podano porównanie najbliższe swojej tolerancji.

| Nr | Przykład | Porównań | Największa różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| L1 | Belka ciągła trzyprzęsłowa | 5 | 0,4584 % (≤ 1 %) | zgodne |
| L2 | Rama portalowa przechyłowa | 4 | 2,166 % (≤ 3 %) | zgodne |
| L3 | Kratownica jednokrotnie statycznie niewyznaczalna | 5 | 0 % (≤ 0,2 %) | zgodne |
| L4 | Ruszt z dwóch belek | 3 | 0 % (≤ 0,5 %) | zgodne |
| L5 | Belka z podporą sprężystą i przegubem | 4 | 0 % (≤ 0,2 %) | zgodne |
| L6 | Płyta prostokątna swobodnie podparta | 3 | 2,185 % (≤ 3 %) | zgodne |
| P1 | Ściana zbiornika walcowego | 3 | 0,5607 % (≤ 3 %) | zgodne |
| P2 | Rura grubościenna pod ciśnieniem (bryły) | 4 | 0,2719 % (≤ 2 %) | zgodne |
| P3 | Belka teowa: żebro pod płytą | 3 | 1,375 % (≤ 3 %) | zgodne |
| P4 | Płyta okrągła utwierdzona | 3 | 0,7298 % (≤ 2 %) | zgodne |
| P5 | Okładzina na czterech belkach | 2 | 0,06165 % (≤ 1 %) | zgodne |
| D1 | Drgania własne belek | 5 | 0,5593 % (≤ 1,5 %) | zgodne |
| G1 | Duże przemieszczenia wspornika | 4 | 0,0446 % (≤ 0,5 %) | zgodne |
| G2 | Przeskok płaskiej kratownicy | 1 | 0,06617 % (≤ 1 %) | zgodne |
| U1 | Wyboczenie słupów o różnym podparciu | 3 | 0,2295 % (≤ 1 %) | zgodne |
| U2 | Wyboczenie przechyłowe ramy | 1 | 0,07165 % (≤ 1 %) | zgodne |
| U3 | Wyboczenie płyt ściskanych i ścinanych | 2 | 0,5712 % (≤ 1,5 %) | zgodne |
| N1 | Nośność graniczna ramy portalowej | 2 | 0,01886 % (≤ 1 %) | zgodne |
| N2 | Przekrój prostokątny zginany z siłą podłużną | 1 | 0,3669 % (≤ 1 %) | zgodne |
| N3 | Nośność graniczna płyty okrągłej | 2 | 3,604 % (≤ 5 %) | zgodne |
| N4 | Nośność graniczna rury grubościennej (bryły) | 1 | 0,2113 % (≤ 2 %) | zgodne |
| N5 | Nośność podłoża pod pasmem (Prandtl) | 1 | 0,7694 % (≤ 3 %) | zgodne |
| N6 | Zarysowanie rozciąganego ściągu żelbetowego | 3 | 0,1013 % (≤ 5 %) | zgodne |
| N7 | Wyciąganie pręta z częściowym poślizgiem | 1 | 0 % (≤ 2 %) | zgodne |
| N8 | Kontakt z tarciem: poślizg i odrywanie | 4 | 0,4 % (≤ 1,5 %) | zgodne |
| N9 | Lina prosta obciążona w środku | 2 | 0 % (≤ 0,5 %) | zgodne |
| N10 | Etapy budowy: belka zespalana podporą | 4 | 0 % (≤ 0,5 %) | zgodne |
| C1 | Ściana dwuwarstwowa – przenikanie ciepła | 2 | 0 % (≤ 0,01 %) | zgodne |
| C2 | Ochładzanie ściany – przepływ nieustalony | 6 | 0,008516 % (≤ 1 %) | zgodne |
| C3 | Filtracja pod budowlą piętrzącą | 1 | 0,2996 % (≤ 2 %) | zgodne |
| C4 | Temperatura: rama i belka utwierdzona | 3 | 0,5861 % (≤ 2 %) | zgodne |
| Z1 | Stateczność zbocza – analiza graniczna | 6 | 2,201 % (≤ 3 %) | zgodne |
| Z2 | Zbocze z wodą w poziomie terenu | 1 | 0,5383 % (≤ 2 %) | zgodne |
| K1 | Płyta żelbetowa jednokierunkowa | 5 | 2,431 % (≤ 3 %) | zgodne |
| K2 | Przebicie płyty przy słupie środkowym | 6 | 0,4447 % (≤ 0,5 %) | zgodne |
| K3 | Belka żelbetowa | 3 | 0,2495 % (≤ 2 %) | zgodne |
| K4 | Smukły słup wspornikowy | 3 | 0 % (≤ 0,5 %) | zgodne |
| K5 | Zakotwienie prętów i odporność ogniowa | 7 | 0 % (≤ 0,1 %) | zgodne |
| M1 | Belka stalowa IPE 300 – zwichrzenie | 3 | 2,587 % (≤ 4 %) | zgodne |
| M2 | Słup ramy przechyłowej HEB 200 | 2 | 0,9266 % (≤ 3 %) | zgodne |
| M3 | Ceownik zimnogięty z półkami usztywnionymi | 4 | 0,07195 % (≤ 0,5 %) | zgodne |
| O1 | Kombinacje i ustawienia obciążenia użytkowego | 3 | 0,2135 % (≤ 1 %) | zgodne |
| T1 | Belka i słup z drewna | 5 | 0,03091 % (≤ 0,5 %) | zgodne |
| F1 | Wiatr CFD: budynek sześcienny | 3 | 10,95 % (≤ 8 %) | NIEZGODNE |
| F2 | Wiatr CFD: budynek niski | 3 | 2,881 % (≤ 8 %) | zgodne |
| F3 | Wiatr CFD: budynek wysoki | 3 | 10,64 % (≤ 8 %) | NIEZGODNE |
| F4 | Wiatr CFD: pojedynczy słup | 1 | 13,21 % (≤ 10 %) | NIEZGODNE |
| F5 | Śnieg CFD: dach przy wyższym budynku | 2 | 7,965 % (≤ 25 %) | zgodne |

## Statyka liniowa

### L1 Belka ciągła trzyprzęsłowa

**Dane:** Przęsła 4, 6 i 5 m, przekrój 0,3 × 0,6 m, E = 30 GPa; q = 20 kN/m na całej długości i siła 50 kN w środku drugiego przęsła.

**Obliczenia ręczne:** Równanie trzech momentów dla podpór B i C, przęsła z zasady superpozycji.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| moment nad podporą B | −77,65 kNm | −77,29 kNm | +0,46 % (≤ 1 %) | zgodne |
| moment nad podporą C | −87 kNm | −86,66 kNm | +0,40 % (≤ 1 %) | zgodne |
| moment w środku przęsła 2 | 82,67 kNm | 83,03 kNm | +0,43 % (≤ 1 %) | zgodne |
| reakcja A | 20,59 kN | 20,68 kN | +0,43 % (≤ 1 %) | zgodne |
| reakcja B | 142,9 kN | 142,8 kN | −0,06 % (≤ 1 %) | zgodne |

*Uwaga:* Różnica wynika z odkształceń postaciowych: program liczy belkę Timoszenki, równanie trzech momentów je pomija.

### L2 Rama portalowa przechyłowa

**Dane:** Słupy 4 m utwierdzone w fundamentach, rygiel 6 m; słupy 0,3 × 0,3 m, rygiel 0,3 × 0,5 m; siła pozioma 30 kN w narożu i q = 15 kN/m na ryglu.

**Obliczenia ręczne:** Metoda przemieszczeń (φB, φC, Δ) ze wzorami transformacyjnymi prętów nieodkształcalnych osiowo i postaciowo.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| przesunięcie rygla | 4,558 mm | 4,657 mm | +2,17 % (≤ 3 %) | zgodne |
| \|M\| u podstawy słupa lewego | 22,69 kNm | 23 kNm | +1,36 % (≤ 3 %) | zgodne |
| \|M\| u podstawy słupa prawego | 40,38 kNm | 40,18 kNm | −0,51 % (≤ 3 %) | zgodne |
| \|M\| w narożu prawym | 46,16 kNm | 45,91 kNm | −0,53 % (≤ 3 %) | zgodne |

*Uwaga:* Metoda ręczna pomija skrócenie słupów i ścinanie, stąd różnice do 3 %.

### L3 Kratownica jednokrotnie statycznie niewyznaczalna

**Dane:** Kwadrat 3 × 3 m z dwiema przekątnymi, pręty stalowe o A = 10 cm², siła pozioma 100 kN w górnym węźle.

**Obliczenia ręczne:** Metoda sił: przecięta jedna przekątna, δ₁₁ i δ₁₀ ze wzoru Maxwella–Mohra.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| siła w pręcie AD | 50 kN | 50 kN | −0,00 % (≤ 0,2 %) | zgodne |
| siła w pręcie BC | −50 kN | −50 kN | −0,00 % (≤ 0,2 %) | zgodne |
| siła w pręcie DC | −50 kN | −50 kN | −0,00 % (≤ 0,2 %) | zgodne |
| siła w pręcie AC | 70,71 kN | 70,71 kN | +0,00 % (≤ 0,2 %) | zgodne |
| siła w pręcie BD | −70,71 kN | −70,71 kN | +0,00 % (≤ 0,2 %) | zgodne |

### L4 Ruszt z dwóch belek

**Dane:** Belki swobodnie podparte 6 m i 4 m skrzyżowane w środkach, przekrój 0,2 × 0,4 m, siła 80 kN w skrzyżowaniu.

**Obliczenia ręczne:** Równość ugięć obu belek w skrzyżowaniu: siła dzieli się odwrotnie do L³/48EI + L/4GAₛ.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| ugięcie skrzyżowania | 2,636 mm | 2,636 mm | −0,00 % (≤ 0,5 %) | zgodne |
| reakcja belki 6 m | 9,254 kN | 9,254 kN | +0,00 % (≤ 0,5 %) | zgodne |
| moment w belce 4 m | 61,49 kNm | 61,49 kNm | −0,00 % (≤ 0,5 %) | zgodne |

### L5 Belka z podporą sprężystą i przegubem

**Dane:** Belka utwierdzona z lewej, długości 8 m (0,3 × 0,5 m), q = 10 kN/m; sprężyna k = 5000 kN/m na prawym końcu. Druga belka: utwierdzona obustronnie 2 × 4 m z przegubem w środku, obciążona tylko lewa połowa.

**Obliczenia ręczne:** Metoda sił: reakcja sprężyny R = f₀ / (f₁ + 1/k); siła w przegubie z równości ugięć końców obu wsporników.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| reakcja sprężyny | 27,06 kN | 27,06 kN | −0,00 % (≤ 0,2 %) | zgodne |
| moment utwierdzenia | −103,5 kNm | −103,5 kNm | +0,00 % (≤ 0,2 %) | zgodne |
| przegub: moment w utwierdzeniu lewym | −49,89 kNm | −49,89 kNm | +0,00 % (≤ 0,2 %) | zgodne |
| przegub: moment w utwierdzeniu prawym | −30,11 kNm | −30,11 kNm | +0,00 % (≤ 0,2 %) | zgodne |

### L6 Płyta prostokątna swobodnie podparta

**Dane:** Płyta 6 × 4 m, t = 0,16 m, ν = 0,2, p = 10 kN/m², siatka 0,2 m, podparcie pionowe na obwodzie, w narożach bez unoszenia.

**Obliczenia ręczne:** Podwójny szereg Naviera (płyta Kirchhoffa), 60 × 60 wyrazów.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| ugięcie środka | 1,854 mm | 1,894 mm | +2,18 % (≤ 3 %) | zgodne |
| moment mx w środku | 6,811 kNm/m | 6,849 kNm/m | +0,56 % (≤ 3 %) | zgodne |
| moment my w środku | 12,54 kNm/m | 12,67 kNm/m | +1,05 % (≤ 3 %) | zgodne |

*Uwaga:* Element MITC4 liczy płytę Reissnera–Mindlina: przy miękkim podparciu brzegu ugięcie jest o 1–3 % większe od ugięcia płyty Kirchhoffa.

## Powłoki, bryły, żebra, okładziny

### P1 Ściana zbiornika walcowego

**Dane:** Ściana utwierdzona w dnie, promień 5 m, wysokość 4 m, t = 0,2 m, ν = 0,2, parcie wody 10 kN/m³; ćwiartka zbiornika z warunkami symetrii, 24 płaskie pasy powłoki.

**Obliczenia ręczne:** Równanie pasma ściany jako belki Timoszenki na sprężystym podłożu Et/R² (M′ = V, V′ = p(z) − Et/R²·w), warunki brzegowe utwierdzenia i brzegu swobodnego – metoda strzałów (Runge–Kutta).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| największe rozsunięcie promieniste | 0,0961 mm | 0,09623 mm | +0,13 % (≤ 2 %) | zgodne |
| moment południkowy na wysokości 0,05 m | 7,887 kNm/m | 7,931 kNm/m | +0,56 % (≤ 3 %) | zgodne |
| moment utwierdzenia z reakcji na obwodzie | 9,192 kNm/m | 9,185 kNm/m | −0,07 % (≤ 3 %) | zgodne |

### P2 Rura grubościenna pod ciśnieniem (bryły)

**Dane:** Promienie 0,5 i 1,0 m, ciśnienie wewnętrzne 1 MPa, płaski stan odkształcenia, ν = 0,3; ćwiartka z brył TET10.

**Obliczenia ręczne:** Rozwiązanie Lamégo.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| przemieszczenie powierzchni wewnętrznej | 4,54 µm | 4,527 µm | −0,27 % (≤ 2 %) | zgodne |
| przemieszczenie powierzchni zewnętrznej | 2,889 µm | 2,882 µm | −0,23 % (≤ 2 %) | zgodne |
| naprężenie obwodowe przy r ≈ 0,6 m | 1278 kPa | 1276 kPa | −0,10 % (≤ 3 %) | zgodne |
| naprężenie obwodowe przy r ≈ 0,8 m | 858,6 kPa | 857,9 kPa | −0,08 % (≤ 3 %) | zgodne |

*Uwaga:* Okrąg zastąpiono łamaną z 12 cięciw na ćwiartkę.

### P3 Belka teowa: żebro pod płytą

**Dane:** Rozpiętość 8 m, płyta 1,2 × 0,12 m (powłoka, ν = 0), żebro 0,3 × 0,4 m pod płytą (pręt), q = 20 kN/m, E = 30 GPa.

**Obliczenia ręczne:** Przekrój teowy jako całość (twierdzenie Steinera), ugięcie od zginania i ścinania środnika.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| ugięcie w środku | 5,819 mm | 5,899 mm | +1,38 % (≤ 3 %) | zgodne |
| siła rozciągająca żebro | 439,4 kN | 437,4 kN | −0,46 % (≤ 2 %) | zgodne |
| moment własny żebra | 41,31 kNm | 41,72 kNm | +1,01 % (≤ 3 %) | zgodne |

### P4 Płyta okrągła utwierdzona

**Dane:** Promień 2 m, t = 0,1 m, p = 10 kN/m², ν = 0,2; wielokąt o 48 bokach.

**Obliczenia ręczne:** Rozwiązanie zamknięte: w₀ = pR⁴/64D + pR²/4κGt, m₀ = (1+ν)pR²/16, mR = −pR²/8.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| ugięcie środka | 0,9696 mm | 0,9625 mm | −0,73 % (≤ 2 %) | zgodne |
| moment w środku (średnia do r = 0,3 m) | 2,936 kNm/m | 2,947 kNm/m | +0,38 % (≤ 2 %) | zgodne |
| moment utwierdzenia z reakcji | 5 kNm/m | 4,972 kNm/m | −0,57 % (≤ 3 %) | zgodne |

### P5 Okładzina na czterech belkach

**Dane:** Ruszt prostokątny 6 × 4 m na czterech narożach, okładzina dwukierunkowa z obciążeniem 5 kN/m².

**Obliczenia ręczne:** Koperta: trapezy na belkach 6 m, trójkąty na belkach 4 m.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| moment w belce 6 m | 38,33 kNm | 38,32 kNm | −0,02 % (≤ 1 %) | zgodne |
| moment w belce 4 m | 13,33 kNm | 13,33 kNm | −0,06 % (≤ 1 %) | zgodne |

## Wyboczenie, drgania, duże przemieszczenia

### D1 Drgania własne belek

**Dane:** Belka stalowa 6 m, 0,1 × 0,12 m (drgania w pionie): utwierdzona obustronnie; utwierdzona–przegubowa; wspornik z masą 1 t na końcu.

**Obliczenia ręczne:** Równania częstości: cos β·ch β = 1; tg β = th β; 1 + cos β·ch β = μβ(sin β·ch β − cos β·sh β), μ – stosunek mas.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| f1, utwierdzona obustronnie | 17,55 Hz | 17,51 Hz | −0,26 % (≤ 1,5 %) | zgodne |
| f2, utwierdzona obustronnie | 48,39 Hz | 48,11 Hz | −0,56 % (≤ 1,5 %) | zgodne |
| f1, utwierdzona–przegubowa | 12,1 Hz | 12,08 Hz | −0,14 % (≤ 1,5 %) | zgodne |
| f2, utwierdzona–przegubowa | 39,2 Hz | 39,06 Hz | −0,37 % (≤ 1,5 %) | zgodne |
| f1, wspornik z masą | 0,9676 Hz | 0,9675 Hz | −0,02 % (≤ 1,5 %) | zgodne |

*Uwaga:* Program uwzględnia podatność na ścinanie, pominiętą w równaniach Eulera–Bernoulliego – stąd częstości mniejsze do około 1 %.

### G1 Duże przemieszczenia wspornika

**Dane:** Wspornik 10 m, 0,4 × 0,2 m, E = 210 GPa, siła pionowa P na końcu o stałym kierunku, PL²/EI = 2 i 8.

**Obliczenia ręczne:** Równanie elastyki EIθ″ = −P·cos θ całkowane metodą Rungego–Kutty ze strzałem na warunek θ′(L) = 0.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| ugięcie końca / L, PL²/EI = 2 | 0,4935 | 0,4936 | +0,02 % (≤ 0,5 %) | zgodne |
| zbliżenie końca / L, PL²/EI = 2 | 0,1606 | 0,1607 | +0,02 % (≤ 0,5 %) | zgodne |
| ugięcie końca / L, PL²/EI = 8 | 0,785 | 0,7853 | +0,04 % (≤ 0,5 %) | zgodne |
| zbliżenie końca / L, PL²/EI = 8 | 0,5048 | 0,5049 | +0,01 % (≤ 0,5 %) | zgodne |

### G2 Przeskok płaskiej kratownicy

**Dane:** Dwa pręty przegubowe ⌀50 mm, rozpiętość 2 × 5 m, strzałka 0,5 m, siła pionowa w kluczu.

**Obliczenia ręczne:** Równowaga w położeniu odkształconym; maksimum P(w) znalezione numerycznie.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| siła przeskoku | 157,1 kN | 157 kN | −0,07 % (≤ 1 %) | zgodne |

### U1 Wyboczenie słupów o różnym podparciu

**Dane:** Słup stalowy 5 m, przekrój 0,1 × 0,1 m: utwierdzony–przegubowy, utwierdzony–swobodny, z obrotową sprężyną u dołu (k = 1500 kNm/rad).

**Obliczenia ręczne:** Równania przestępne: tg(kL) = kL; cos(kL) = 0; dla sprężyny tg(x) = x·c/(c + x²), gdzie c = kL/EI.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| Ncr, słup utwierdzony–przegubowy | 1413 kN | 1410 kN | −0,23 % (≤ 1 %) | zgodne |
| Ncr, słup utwierdzony–swobodny | 172,7 kN | 172,7 kN | −0,03 % (≤ 1 %) | zgodne |
| Ncr, słup sprężyna–przegub | 1040 kN | 1038 kN | −0,16 % (≤ 1 %) | zgodne |

### U2 Wyboczenie przechyłowe ramy

**Dane:** Słupy 4 m przegubowe u dołu, rygiel 6 m; wszystkie pręty 0,1 × 0,1 m, stal; siły pionowe na obu słupach.

**Obliczenia ręczne:** Równanie wyboczenia antysymetrycznego: x·tg x = 6·(Ib/b)/(Ic/h), x = h√(N/EI).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| Ncr słupa | 174,9 kN | 174,8 kN | −0,07 % (≤ 1 %) | zgodne |

### U3 Wyboczenie płyt ściskanych i ścinanych

**Dane:** Blacha 1 × 1 m, t = 10 mm, podparta przegubowo na obwodzie; raz ściskanie nx = 100 kN/m, raz czyste ścinanie nxy = 100 kN/m.

**Obliczenia ręczne:** Ściskanie: k = 4. Ścinanie: metoda Ritza z 12 × 12 funkcjami sinus (dokładnie k = 9,32).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| współczynnik k, ściskanie | 4 | 3,977 | −0,57 % (≤ 1,5 %) | zgodne |
| współczynnik k, ścinanie | 9,325 | 9,366 | +0,44 % (≤ 1,5 %) | zgodne |

## Plastyczność, zarysowanie, poślizg, kontakt, cięgna, etapy

### N1 Nośność graniczna ramy portalowej

**Dane:** Rama 6 × 4 m utwierdzona, pręty 0,1 × 0,1 m, fy = 235 MPa; siła pozioma H = 30 kN w narożu i pionowa V = 60 kN w środku rygla, mnożnik λ.

**Obliczenia ręczne:** Metoda kinematyczna: najmniejszy mnożnik z mechanizmów belkowego (4Mp), przechyłowego (4Mp) i złożonego (6Mp).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| mnożnik graniczny, przekroje włókniste | 1,175 | 1,175 | +0,02 % (≤ 1 %) | zgodne |
| mnożnik graniczny, przeguby plastyczne (zadana nośność My) | 1,175 | 1,175 | +0,00 % (≤ 0,5 %) | zgodne |

### N2 Przekrój prostokątny zginany z siłą podłużną

**Dane:** Wspornik 1 m, 0,1 × 0,2 m, fy = 235 MPa, na końcu siła rozciągająca 3000 kN i moment 120 kNm rosnące razem.

**Obliczenia ręczne:** Krzywa interakcji M/Mp + (N/Np)² = 1.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| mnożnik graniczny | 1,061 | 1,057 | −0,37 % (≤ 1 %) | zgodne |

### N3 Nośność graniczna płyty okrągłej

**Dane:** Płyta stalowa R = 1 m, t = 20 mm, fy = 235 MPa, utwierdzona na obwodzie; ćwiartka wielokąta o 48 bokach.

**Obliczenia ręczne:** Równowaga (r·m\_r)′ = m\_φ − p·r²/2 z warunkiem plastyczności Hubera–Misesa, całkowana od środka; p dobrane tak, że m\_r(R) = −2mp/√3.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| p·R²/mp, siatka 0,03 m | 12,55 | 13 | +3,60 % (≤ 5 %) | zgodne |
| p·R²/mp, ekstrapolacja liniowa z siatek 0,05 i 0,03 m | 12,55 | 12,4 | −1,21 % (≤ 2 %) | zgodne |

*Uwaga:* Przegub plastyczny przy utwierdzeniu ma w modelu szerokość elementu, więc wynik jest zawyżony proporcjonalnie do boku siatki: 0,08 m – o 10 %, 0,05 m – o 7 %, 0,03 m – o 4 %. W strefach przewidywanych załomów siatkę trzeba zagęścić.

### N4 Nośność graniczna rury grubościennej (bryły)

**Dane:** Promienie 0,1 i 0,2 m, fy = 235 MPa bez wzmocnienia, płaski stan odkształcenia; ćwiartka z brył TET10.

**Obliczenia ręczne:** p = 2/√3 · fy · ln(b/a).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| ciśnienie graniczne | 188,1 MPa | 187,7 MPa | −0,21 % (≤ 2 %) | zgodne |

### N5 Nośność podłoża pod pasmem (Prandtl)

**Dane:** Grunt nieważki φ = 0, c = 10 kPa, pasmo o szerokości 2 m; połowa układu z brył, płaski stan odkształcenia.

**Obliczenia ręczne:** q = (2 + π)·c.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| obciążenie graniczne | 51,42 kPa | 51,81 kPa | +0,77 % (≤ 3 %) | zgodne |

### N6 Zarysowanie rozciąganego ściągu żelbetowego

**Dane:** Ściana (powłoka) 2 × 0,2 m, t = 0,2 m, pręt ⌀20 w osi zespolony z betonem, fct = 2 MPa, E = 30 GPa, siła osiowa 150 kN na końcach pręta.

**Obliczenia ręczne:** W rysie całą siłę przenosi stal: N = P; wydłużenie między wydłużeniem przekroju niezarysowanego a samego pręta.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| siła w stali w rysie | 150 kN | 150,2 kN | +0,10 % (≤ 5 %) | zgodne |
| wydłużenie między przekrojem niezarysowanym a samym prętem | tak | tak | – | zgodne |
| beton zarysowany | tak | tak | – | zgodne |

### N7 Wyciąganie pręta z częściowym poślizgiem

**Dane:** Pręt ⌀20 mm (E = 200 GPa) w sztywnym bloku na długości 0,8 m; przyczepność sprężysto-plastyczna τ = 2 MPa przy s₁ = 1 mm; siła 75 kN.

**Obliczenia ręczne:** Strefa poślizgu o długości x i część sprężysta: P = τπd·x + (τπd/α)·tgh α(L−x), α² = τπd/(s₁·EA).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| wysunięcie końca pręta | 1,041 mm | 1,041 mm | −0,00 % (≤ 2 %) | zgodne |

### N8 Kontakt z tarciem: poślizg i odrywanie

**Dane:** Blok 1 × 1 × 0,5 m na bloku, μ = 0,5, nacisk 100 kPa. Poślizg przy rosnącej sile poziomej; blok sztywny z siłą na mimośrodzie 0,3 m na cienkiej podatnej warstwie.

**Obliczenia ręczne:** FS = μN/H; bryła naprężeń trójkątna na długości 3(b/2 − e), σmax = 2N/(3(b/2 − e)).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| zapas na poślizg przy H = 30 kN | 1,667 | 1,66 | −0,40 % (≤ 1,5 %) | zgodne |
| nacisk w x = 0,95 m | 61,11 kPa | 61,08 kPa | −0,05 % (≤ 3 %) | zgodne |
| nacisk w x = 0,7 m | 33,33 kPa | 33,35 kPa | +0,04 % (≤ 3 %) | zgodne |
| nacisk w części oderwanej | 0 kPa | 0 kPa | +0,00 % (dokładnie) | zgodne |

### N9 Lina prosta obciążona w środku

**Dane:** Lina ⌀10 mm, rozpiętość 10 m, E = 200 GPa, siła 5 kN w środku, bez napięcia wstępnego.

**Obliczenia ręczne:** Równowaga w położeniu odkształconym: 2N·f/l = P, N = EA(l − l₀)/l₀.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| zwis | 341,8 mm | 341,8 mm | +0,00 % (≤ 0,5 %) | zgodne |
| siła w linie | 36,66 kN | 36,66 kN | +0,00 % (≤ 0,5 %) | zgodne |

### N10 Etapy budowy: belka zespalana podporą

**Dane:** Belka 8 m, 0,2 × 0,4 m. Etap 1: g = 10 kN/m bez podpory; etap 2: dodana podpora w środku; etap 3: q = 15 kN/m; etap 4: podpora usunięta.

**Obliczenia ręczne:** Superpozycja: po etapie 3 M = gL²/8 − qL²/32 (z poprawką na ścinanie z metody sił), po etapie 4 – belka swobodnie podparta pod g + q.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| ugięcie po etapie 1 | 16,76 mm | 16,76 mm | −0,00 % (≤ 0,5 %) | zgodne |
| reakcja podpory po etapie 3 | 74,89 kN | 74,89 kN | +0,00 % (≤ 0,5 %) | zgodne |
| moment w środku po etapie 3 | 50,21 kNm | 50,21 kNm | −0,00 % (≤ 0,5 %) | zgodne |
| ugięcie po etapie 4 | 41,91 mm | 41,91 mm | −0,00 % (≤ 0,5 %) | zgodne |

## Zbocza, woda, ciepło, temperatura

### C1 Ściana dwuwarstwowa – przenikanie ciepła

**Dane:** Warstwy 0,2 m (λ = 1,7) i 0,1 m (λ = 0,04 W/mK), +20 °C z α = 7,7 i −20 °C z α = 25 W/m²K.

**Obliczenia ręczne:** Suma oporów cieplnych.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| temperatura powierzchni wewnętrznej | 18,14 °C | 18,14 °C | −0,00 % (≤ 0,01 %) | zgodne |
| temperatura styku warstw | 16,45 °C | 16,45 °C | −0,00 % (≤ 0,01 %) | zgodne |

### C2 Ochładzanie ściany – przepływ nieustalony

**Dane:** Ściana 0,4 m, λ = 2 W/mK, ρc = 1 MJ/m³K, z 100 °C, obie strony omywane powietrzem 0 °C, α = 10 W/m²K (Bi = 1).

**Obliczenia ręczne:** Szereg Fouriera z pierwiastkami β·tg β = Bi.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| środek po 3 h | 75,01 °C | 75,01 °C | +0,00 % (≤ 1 %) | zgodne |
| powierzchnia po 3 h | 48,97 °C | 48,96 °C | −0,01 % (≤ 1 %) | zgodne |
| środek po 6 h | 50,32 °C | 50,32 °C | −0,00 % (≤ 1 %) | zgodne |
| powierzchnia po 6 h | 32,82 °C | 32,81 °C | −0,00 % (≤ 1 %) | zgodne |
| środek po 12 h | 22,62 °C | 22,62 °C | −0,01 % (≤ 1 %) | zgodne |
| powierzchnia po 12 h | 14,75 °C | 14,75 °C | −0,01 % (≤ 1 %) | zgodne |

### C3 Filtracja pod budowlą piętrzącą

**Dane:** Warstwa przepuszczalna 6 m, k = 10⁻⁴ m/s, płaskie szczelne dno 8 m, różnica poziomów wody 5 m; obszar 30 m na każdą stronę.

**Obliczenia ręczne:** Odwzorowanie konforemne: Q = k·ΔH·K(√(1−m²))/(2K(m)), m = tgh(πB/4T) (Harr).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| wydatek na 1 m | 19,52 m³/d | 19,58 m³/d | +0,30 % (≤ 2 %) | zgodne |

### C4 Temperatura: rama i belka utwierdzona

**Dane:** Belka utwierdzona obustronnie 6 m, 0,2 × 0,4 m, ogrzana o 30 K z różnicą 20 K między krawędziami; portal o słupach utwierdzonych (b = 6, h = 4 m, pręty 0,3 × 0,3 m), rygiel ogrzany o 40 K.

**Obliczenia ręczne:** N = −EA·αΔT, M = EI·αΔT/h; rama – metoda przemieszczeń z wydłużeniem rygla αΔT·b.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| siła podłużna | −720 kN | −720 kN | −0,00 % (≤ 0,2 %) | zgodne |
| moment zginający | 16 kNm | 16 kNm | +0,00 % (≤ 0,2 %) | zgodne |
| rama: moment u podstawy słupa | 5,685 kNm | 5,652 kNm | −0,59 % (≤ 2 %) | zgodne |

### Z1 Stateczność zbocza – analiza graniczna

**Dane:** Wysokość 8 m, γ = 20 kN/m³: nachylenie 60°, φ = 20°, c = 20 kPa; nachylenie 45°, φ = 25°, c = 15 kPa; nachylenie 70°, φ = 0, c = 40 kPa. ψ = φ.

**Obliczenia ręczne:** Twierdzenie kinematyczne: obrót bryły po spirali logarytmicznej przez podstawę skarpy, najmniejsze F z 155 000 spiral.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| FS, MES, β = 60°, φ = 20° | 1,171 | 1,197 | +2,20 % (≤ 3 %) | zgodne |
| FS, Bishop, β = 60°, φ = 20° | 1,171 | 1,149 | −1,88 % (≤ 3 %) | zgodne |
| FS, MES, β = 45°, φ = 25° | 1,387 | 1,416 | +2,04 % (≤ 3 %) | zgodne |
| FS, Bishop, β = 45°, φ = 25° | 1,387 | 1,383 | −0,33 % (≤ 3 %) | zgodne |
| FS, MES, β = 70°, φ = 0° | 1,2 | 1,197 | −0,23 % (≤ 3 %) | zgodne |
| FS, Bishop, β = 70°, φ = 0° | 1,2 | 1,199 | −0,01 % (≤ 3 %) | zgodne |

*Uwaga:* Rozwiązanie kinematyczne jest oszacowaniem od góry. Wynik MES maleje z zagęszczaniem siatki (β = 45°: 0,8 m – 1,434; 0,5 m – 1,416; 0,35 m – 1,404), jest więc zawyżony o 1–3 %, po stronie niebezpiecznej; dlatego program podaje obok wynik Bishopa.

### Z2 Zbocze z wodą w poziomie terenu

**Dane:** Nachylenie 1:2, grunt niespoisty φ = 40°, γsr = 20 kN/m³, zwierciadło w powierzchni zbocza (rozkład hydrostatyczny od zwierciadła).

**Obliczenia ręczne:** Zbocze nieskończone: F = (1 − γw/(γ·cos²β))·tg φ / tg β.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| FS, Bishop | 0,6293 | 0,6327 | +0,54 % (≤ 2 %) | zgodne |

## Wymiarowanie: beton, stal, drewno; kombinacje

### K1 Płyta żelbetowa jednokierunkowa

**Dane:** Pasmo 5 × 1 m, t = 0,20 m, C30/37, B500, otulina 25 mm, ⌀10; g = 8 kN/m² (z ciężarem), q = 4 kN/m²; φ = 2, bez skurczu.

**Obliczenia ręczne:** Zbrojenie: nośność przekroju scałkowana w 4000 warstw z wykresem parabola–prostokąt (program: blok prostokątny). Ugięcie: krzywizny (7.18) scałkowane wzdłuż pasma. VRd,c (6.2), rysa (7.8)–(7.11).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| zbrojenie w środku przęsła | 742,3 mm²/m | 740,5 mm²/m | −0,25 % (≤ 2 %) | zgodne |
| szerokość rysy, ⌀10 co 90 mm | 0,1318 mm | 0,1315 mm | −0,24 % (≤ 3 %) | zgodne |
| ugięcie długotrwałe (stan zarysowany) | 20,56 mm | 20,42 mm | −0,67 % (≤ 4 %) | zgodne |
| siła poprzeczna przy podporze (średnia) | 35,7 kN/m | 34,83 kN/m | −2,43 % (≤ 3 %) | zgodne |
| vRd,c (6.2a) | 0,6398 MPa | 0,6396 MPa | −0,02 % (≤ 1 %) | zgodne |

### K2 Przebicie płyty przy słupie środkowym

**Dane:** Słup 0,4 × 0,4 m pod środkiem płyty 6 × 6 m, t = 0,25 m, C30/37, ⌀16 co 125 mm górą w obu kierunkach (otulina 25 mm), q = 15 kN/m² obliczeniowo, obciążenie symetryczne.

**Obliczenia ręczne:** vEd = V/(u₁d), u₁ = 4c + 4πd; vRd,c (6.47) z ρ = √(ρxρy); obwód słupa vRd,max = 0,4ν·fcd.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| siła przebijająca | 540 kN | 540 kN | −0,00 % (≤ 1 %) | zgodne |
| obwód kontrolny u₁ | 4,226 m | 4,226 m | +0,00 % (≤ 0,5 %) | zgodne |
| β przy symetrii | 1 | 1 | +0,00 % (≤ 0,5 %) | zgodne |
| naprężenie na obwodzie u₁ | 0,6113 MPa | 0,6113 MPa | −0,00 % (≤ 0,5 %) | zgodne |
| vRd,c | 0,7244 MPa | 0,7276 MPa | +0,44 % (≤ 0,5 %) | zgodne |
| vRd,max przy słupie | 4,526 MPa | 4,526 MPa | +0,00 % (≤ 0,5 %) | zgodne |

### K3 Belka żelbetowa

**Dane:** Belka 6 m, 0,3 × 0,5 m, C30/37, otulina 25 mm, strzemiona ⌀8, pręty ⌀20 (d = 0,457 m), g = 20, q = 10 kN/m; φ = 2.

**Obliczenia ręczne:** Zginanie – przekrój w warstwach; strzemiona (6.8) z cot θ = 2; ugięcie – krzywizny scałkowane dwukrotnie.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| zbrojenie w środku przęsła | 1032 mm² | 1030 mm² | −0,25 % (≤ 2 %) | zgodne |
| strzemiona przy podporze Asw/s | 352,3 mm²/m | 352,3 mm²/m | −0,00 % (≤ 1 %) | zgodne |
| ugięcie długotrwałe | 12,78 mm | 12,8 mm | +0,19 % (≤ 3 %) | zgodne |

### K4 Smukły słup wspornikowy

**Dane:** Słup 4 m, 0,3 × 0,3 m, C30/37, N = 400 kN, H = 10 kN u góry (obliczeniowe), ⌀20, strzemiona ⌀8, otulina 25 mm; l₀ = 2l, φef = 0.

**Obliczenia ręczne:** Metoda nominalnej krzywizny, 5.8.8: 1/r₀ = εyd/(0,45d), e₂ = (1/r)·l₀²/10.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| smukłość | 92,38 | 92,38 | +0,00 % (≤ 0,1 %) | zgodne |
| mimośród e₂ | 120,3 mm | 120,3 mm | +0,00 % (≤ 0,5 %) | zgodne |
| moment II rzędu u podstawy | 88,12 kNm | 88,12 kNm | −0,00 % (≤ 0,5 %) | zgodne |

### K5 Zakotwienie prętów i odporność ogniowa

**Dane:** C30/37, pręt ⌀12 w pełni wykorzystany, otulina 25 mm, rozstaw 200 mm, dobre warunki; płyta jednokierunkowa i płyta na słupach REI 120.

**Obliczenia ręczne:** (8.2)–(8.4), (8.10): fbd = 2,25·0,7·fctm/1,4, lb,rqd = ⌀·fyd/(4fbd); tablice 5.8 i 5.9 PN-EN 1992-1-2.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| fbd | 3,259 MPa | 3,259 MPa | +0,00 % (≤ 0,1 %) | zgodne |
| lbd pręta prostego | 335,2 mm | 335,2 mm | +0,00 % (≤ 0,2 %) | zgodne |
| długość zakładu (100 %) | 502,9 mm | 502,9 mm | +0,00 % (≤ 0,2 %) | zgodne |
| REI 120, płyta jednokierunkowa: grubość | 120 mm | 120 mm | +0,00 % (dokładnie) | zgodne |
| REI 120, płyta jednokierunkowa: a | 40 mm | 40 mm | +0,00 % (dokładnie) | zgodne |
| REI 120, płyta na słupach: grubość | 200 mm | 200 mm | +0,00 % (dokładnie) | zgodne |
| REI 120, płyta na słupach: a | 35 mm | 35 mm | +0,00 % (dokładnie) | zgodne |

### M1 Belka stalowa IPE 300 – zwichrzenie

**Dane:** S235, L = 6 m, g = q = 5 kN/m na pasie górnym, podparcie widełkowe na końcach.

**Obliczenia ręczne:** Mcr z równania różniczkowego zwichrzenia EIω·θ⁗ − GIt·θ″ − (M²/EIz)·θ − q·zg·θ = 0, różnice skończone (200 przedziałów); χLT wg 6.3.2.3; wartości przekroju z katalogu.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| wykorzystanie nośności przekroju | 0,4342 | 0,4338 | −0,09 % (≤ 1 %) | zgodne |
| wykorzystanie przy zwichrzeniu | 0,8809 | 0,883 | +0,23 % (≤ 2 %) | zgodne |
| ugięcie | 9,617 mm | 9,865 mm | +2,59 % (≤ 4 %) | zgodne |

*Uwaga:* Ugięcie programu zawiera ścinanie środnika (ok. 2–3 %).

### M2 Słup ramy przechyłowej HEB 200

**Dane:** Rama 8 × 5 m, słupy HEB 200 przegubowe u dołu, rygiel IPE 400, S355, siły 500 kN (obl.) na słupach; z płaszczyzny ramy stężona w węzłach.

**Obliczenia ręczne:** Długość wyboczeniowa z równania x·tg x = 6(Ib/b)/(Ic/h), Lcr = πh/x; χ z krzywej b.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| długość wyboczeniowa w płaszczyźnie ramy | 10,65 m | 10,72 m | +0,60 % (≤ 2 %) | zgodne |
| wykorzystanie na wyboczenie | 0,6059 | 0,6115 | +0,93 % (≤ 3 %) | zgodne |

### M3 Ceownik zimnogięty z półkami usztywnionymi

**Dane:** C 200 × 70 × 20 × 2 mm, S350GD, r = 3 mm: ściskanie osiowe; oraz zwykły ceownik 200 × 70 × 2 mm – wycinkowy moment bezwładności i środek ścinania.

**Obliczenia ręczne:** PN-EN 1993-1-3, 5.5.3.2: iteracja χd sprężyny półki z usztywnieniem, szerokości efektywne wg PN-EN 1993-1-5; Iω = tb³h²(3b + 2h)/(12(6b + h)), e = 3b²/(h + 6b).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| Iω zwykłego ceownika | 2115 cm⁶ | 2115 cm⁶ | +0,00 % (≤ 0,2 %) | zgodne |
| położenie środka ścinania od środnika | 23,34 mm | 23,34 mm | +0,00 % (≤ 0,2 %) | zgodne |
| χd usztywnienia | 0,7283 | 0,7283 | +0,00 % (≤ 0,5 %) | zgodne |
| Aeff przy ściskaniu | 448 mm² | 447,7 mm² | −0,07 % (≤ 0,5 %) | zgodne |

### O1 Kombinacje i ustawienia obciążenia użytkowego

**Dane:** G, Q (kat. B), S, W – kombinacje (6.10a/b); belka czteroprzęsłowa 4 × 6 m z q = 10 kN/m w dowolnych przęsłach.

**Obliczenia ręczne:** Największa suma γψF z wypisanych ręcznie wariantów; belka – obwiednia wszystkich 16 ustawień z równania trzech momentów.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| największa wartość STR (6.10a/b) | 99,7 kN | 99,7 kN | +0,00 % (dokładnie) | zgodne |
| największy moment przęsłowy | 35,87 kNm | 35,88 kNm | +0,03 % (≤ 1 %) | zgodne |
| największy moment podporowy | −43,39 kNm | −43,3 kNm | +0,21 % (≤ 1 %) | zgodne |

### T1 Belka i słup z drewna

**Dane:** Belka C24 100 × 240 mm, 5 m, g = 1, q = 2 kN/m, klasa użytkowania 1; słup GL24h 160 × 160 mm, 4 m, N = 100 kN (obl., średniotrwałe), klasa 3.

**Obliczenia ręczne:** PN-EN 1995-1-1: (6.11), (6.13) z kcr = 0,67, (6.25)–(6.29), (2.3), (2.4).

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| zginanie | 0,9588 | 0,9588 | −0,00 % (≤ 0,5 %) | zgodne |
| ścinanie | 0,4121 | 0,4121 | −0,00 % (≤ 0,5 %) | zgodne |
| winst | 19,95 mm | 19,94 mm | −0,03 % (≤ 0,5 %) | zgodne |
| wfin | 26,33 mm | 26,32 mm | −0,03 % (≤ 0,5 %) | zgodne |
| wyboczenie słupa | 0,6589 | 0,6589 | +0,00 % (≤ 0,5 %) | zgodne |

## Wiatr i śnieg z symulacji opływu (CFD)

### F1 Wiatr CFD: budynek sześcienny

**Dane:** Budynek zamknięty: 12 m wzdłuż wiatru, 12 m w poprzek, wysokość 12 m, dach płaski, teren kategorii II, dokładność „normalne”.

**Obliczenia ręczne:** PN-EN 1991-1-4: 7.2.2 (ściany D i E, tablica 7.1) działające jednocześnie, bez współczynnika korelacji z 7.2.2(3); ciśnienie wewnętrzne się znosi.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| siła oporu / (qp·A) | 1,3 | 1,293 | −0,53 % (≤ 25 %) | zgodne |
| siła boczna / opór | 0 | 0,1095 | +10,95 % (≤ 8 %) | NIEZGODNE |
| wpływ ciśnienia wewnętrznego na dach / (qp·A) | 0,5 | 0,5 | −0,00 % (≤ 1 %) | zgodne |

*Uwaga:* Tolerancja 25 %: norma podaje jedną wartość dla szerokiej grupy budynków, a symulacja – pole ciśnień konkretnej bryły. Norma pozwala zmniejszyć sumę parcia i ssania ścian (0,85 dla h/d ≤ 1), bo ich wartości szczytowe nie występują w tej samej chwili; KAYENN tego zmniejszenia nie stosuje (strona bezpieczna), więc porównano wartości bez niego. Ze zmniejszeniem różnice wyniosłyby +17 % (F1), +27 % (F2) i +17 % (F3). Siła boczna powinna być zerem z symetrii; to, co zostaje, jest rozrzutem średniej ze skończonego czasu (ok. 40 h/U, kilkadziesiąt sekund wiatru). Sprawdzono to na sześcianie z innymi podmuchami (dokładność „szybkie”): opór 1,01–1,18, siła boczna 4–6 % oporu.

### F2 Wiatr CFD: budynek niski

**Dane:** Budynek zamknięty: 12 m wzdłuż wiatru, 24 m w poprzek, wysokość 6 m, dach płaski, teren kategorii II, dokładność „normalne”.

**Obliczenia ręczne:** PN-EN 1991-1-4: 7.2.2 (ściany D i E, tablica 7.1) działające jednocześnie, bez współczynnika korelacji z 7.2.2(3); ciśnienie wewnętrzne się znosi.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| siła oporu / (qp·A) | 1,1 | 1,186 | +7,78 % (≤ 25 %) | zgodne |
| siła boczna / opór | 0 | −0,02881 | −2,88 % (≤ 8 %) | zgodne |
| wpływ ciśnienia wewnętrznego na dach / (qp·A) | 0,5 | 0,5 | +0,00 % (≤ 1 %) | zgodne |

*Uwaga:* Tolerancja 25 %: norma podaje jedną wartość dla szerokiej grupy budynków, a symulacja – pole ciśnień konkretnej bryły. Norma pozwala zmniejszyć sumę parcia i ssania ścian (0,85 dla h/d ≤ 1), bo ich wartości szczytowe nie występują w tej samej chwili; KAYENN tego zmniejszenia nie stosuje (strona bezpieczna), więc porównano wartości bez niego. Ze zmniejszeniem różnice wyniosłyby +17 % (F1), +27 % (F2) i +17 % (F3). Siła boczna powinna być zerem z symetrii; to, co zostaje, jest rozrzutem średniej ze skończonego czasu (ok. 40 h/U, kilkadziesiąt sekund wiatru). Sprawdzono to na sześcianie z innymi podmuchami (dokładność „szybkie”): opór 1,01–1,18, siła boczna 4–6 % oporu.

### F3 Wiatr CFD: budynek wysoki

**Dane:** Budynek zamknięty: 12 m wzdłuż wiatru, 12 m w poprzek, wysokość 30 m, dach płaski, teren kategorii II, dokładność „normalne”.

**Obliczenia ręczne:** PN-EN 1991-1-4: 7.2.2 (ściany D i E, tablica 7.1) działające jednocześnie, bez współczynnika korelacji z 7.2.2(3); ciśnienie wewnętrzne się znosi.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| siła oporu / (qp·A) | 1,375 | 1,452 | +5,61 % (≤ 25 %) | zgodne |
| siła boczna / opór | 0 | 0,1064 | +10,64 % (≤ 8 %) | NIEZGODNE |
| wpływ ciśnienia wewnętrznego na dach / (qp·A) | 0,5 | 0,5 | +0,00 % (≤ 1 %) | zgodne |

*Uwaga:* Tolerancja 25 %: norma podaje jedną wartość dla szerokiej grupy budynków, a symulacja – pole ciśnień konkretnej bryły. Norma pozwala zmniejszyć sumę parcia i ssania ścian (0,85 dla h/d ≤ 1), bo ich wartości szczytowe nie występują w tej samej chwili; KAYENN tego zmniejszenia nie stosuje (strona bezpieczna), więc porównano wartości bez niego. Ze zmniejszeniem różnice wyniosłyby +17 % (F1), +27 % (F2) i +17 % (F3). Siła boczna powinna być zerem z symetrii; to, co zostaje, jest rozrzutem średniej ze skończonego czasu (ok. 40 h/U, kilkadziesiąt sekund wiatru). Sprawdzono to na sześcianie z innymi podmuchami (dokładność „szybkie”): opór 1,01–1,18, siła boczna 4–6 % oporu.

### F4 Wiatr CFD: pojedynczy słup

**Dane:** Słup 0,3 × 0,3 m, wysokość 6 m, teren kategorii II.

**Obliczenia ręczne:** PN-EN 1991-1-4, 7.6: cf,0 = 2,1 (d/b = 1), ψr = ψλ = 1; siła Σ cf·qp(z)·b.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| opór słupa | 2,082 kN | 2,357 kN | +13,21 % (≤ 10 %) | NIEZGODNE |

*Uwaga:* cf,0 jest daną symulacji (opór pręta wprowadzany do opływu). Przykład sprawdza, czy opór, który sam spowalnia strumień, oddaje pełną siłę. Nadwyżka jest po stronie bezpiecznej. Sprawdzono, skąd się bierze: bez podmuchów program daje +6 %, a z trzema różnymi zestawami podmuchów od +4 % do +13 % – to rozrzut średniej ze skończonego czasu.

### F5 Śnieg CFD: dach przy wyższym budynku

**Dane:** Dach niższy 12 × 20 m (h = 4 m) przy budynku 10 × 20 m wyższym o 4 m, sk = 0,9 kN/m², wiatr od strony budynku wyższego.

**Obliczenia ręczne:** PN-EN 1991-1-3: 5.3.2 (μ₁ = 0,8); 5.3.6: μw = (b₁ + b₂)/2h = 2,75, nie więcej niż γh/sk i 4.

| Wielkość | Ręcznie | KAYENN | Różnica (tolerancja) | Wynik |
| --- | --- | --- | --- | --- |
| bez wiatru: suma / (sk·A) | 0,8 | 0,8 | −0,00 % (≤ 2 %) | zgodne |
| największe s/sk zaspy przy uskoku | 2,75 | 2,969 | +7,97 % (≤ 25 %) | zgodne |

## Zakres i ograniczenia

- Przykłady są proste, bo tylko takie da się policzyć ręcznie. Sprawdzają metody programu, a nie poprawność modelu, który zbuduje użytkownik.
- Wynik MES zależy od siatki. W przykładach z plastycznością i zboczach podano w uwagach, jak zbiega przy jej zagęszczaniu.
- Nośność graniczna i stateczność zbocza z MES zbiegają do wyniku dokładnego od góry, czyli od strony niebezpiecznej. Siatkę trzeba zagęszczać do chwili, gdy wynik przestaje się zmieniać.
- Wiatr i śnieg CFD porównano z normą tylko co do rzędu wielkości i sił wypadkowych. Norma uogólnia wiele kształtów, a symulacja liczy jeden. Poza tolerancją są 3 porównania symulacji wiatru (F1, F3, F4): wynik jest średnią z krótkiego czasu i ma rozrzut statystyczny kilku procent oporu, do ok. 13 % w sprawdzonych przypadkach.
- Nie sprawdzono osobnymi przykładami: redystrybucji i uśredniania momentów w płytach, ścian z efektami II rzędu, zbrojenia gruntu w zboczu i sprawdzenia według PN-EN 1997-1. Pokrywają je testy programu z obliczeniami ręcznymi.
- Obciążenia normowe sprawdza osobny dokument: [walidacja_pl.md](walidacja_pl.md).
