=== algo-snow | Jak liczone jest obciążenie śniegiem | śnieg wzór mu sk ce ct zaspa metoda pn-en 1991-1-3
> Wzory, ograniczenia i ustalenia załącznika krajowego stojące za każdą liczbą raportu śniegowego.

## Wzór podstawowy {#base algo snow}
Obciążenie na rzut dachu to śnieg na gruncie pomnożony przez trzy współczynniki (5.1):

$$s = \mu_i C_e C_t s_k$$

- $s_k$ – Tablica NB.1, ze strefy i wysokości A,
- $C_e$ – Tablica 5.1: 0,8 teren wystawiony na wiatr, 1,0 normalny, 1,2 osłonięty,
- $C_t$ – 1,0 albo wzór (NB.1) dla ogrzewanego dachu szklanego o U od 1 do 4,5 W/m²K.

Działa w dół na rzut poziomy, a nie na połać.

## Inny okres powrotu {#return algo snow}
Dla n innego niż 50 lat (Załącznik D):

$$s_n = s_k \frac{1 - V \frac{\sqrt{6}}{\pi} (\ln(-\ln(1 - 1/n)) + 0,57722)}{1 + 2,5923 V}$$

gdzie $V = 0,8 \exp(-0,0006 A)$ i n ≥ 5. Dla n = 50 wzór daje z powrotem $s_k$.

## Współczynniki kształtu {#shape algo snow}
| Dach | Współczynniki |
| --- | --- |
| jedno- i dwupołaciowy (5.3.2, 5.3.3) | μ₁ = 0,8 do 30°, dalej maleje liniowo do 0 przy 60°; z barierkami albo attyką co najmniej 0,8; przypadki (i)–(iii) z Rys. 5.3 |
| wielopołaciowy (5.3.4) | (i) μ₁ na połaciach, (ii) μ₂ dla średniego kąta we wszystkich koszach jednocześnie; μ₂ = 1,6, gdy połać ma ponad 60° (NA.9) |
| walcowy (5.3.5) | μ₃ = 0,2 + 10h/b, najwyżej 2,0, gdzie styczna ma do 60°; dalej 0; (ii) i (iii) to odbicia lustrzane |

![Współczynniki kształtu w zależności od kąta](svg:snow-mu)

## Przy wyższej budowli {#taller algo snow}
Na niższym dachu (5.3.6) $\mu_2 = \mu_s + \mu_w$:

$$\mu_w = \frac{b_1 + b_2}{2h} \le \frac{\gamma h}{s_k}$$

przy 0,8 ≤ μw ≤ 4 i γ = 2 kN/m³. Zaspa ma długość ls = 2h, od 5 do 15 m. μs pochodzi od śniegu zsuwającego się z wyższego dachu: nic do 15°, a powyżej połowa obciążenia przyległej połaci rozłożona w trójkąt na ls.

![Obciążenie niższego dachu](svg:snow-taller)

## Przy attykach i przeszkodach {#obstacle algo snow}
Według 6.2 zaspa ma μ₂ = γh/sk od 0,8 do 2,0 i maleje do μ₁ = 0,8 na długości ls = 2h (5–15 m). Attyka daje zaspy wzdłuż wszystkich krawędzi; w narożu decyduje bliższa.

## Zaspy wyjątkowe {#exceptional algo snow}
Załącznik B z ustaleniami NB1.3, NB1.10 i NB1.11 załącznika krajowego: $s = \mu s_k$ bez Ce i Ct, a poza zaspą na dachu nie ma śniegu. Przypadek jest wyjątkowy.

| Miejsce | μ | Długość ls |
| --- | --- | --- |
| dach przy wyższej budowli (B3) | min(2h/sk; 2b/ls; 8), b – większa z szerokości | min(5h; szerokość niższego dachu; 15 m) |
| attyka na obwodzie dachu płaskiego, przy okapie albo na szczycie (B4) | min(2h/sk; 2b/ls; 8) | min(5h; b₁; 15 m) |
| przeszkoda na dachu (B4(2)) | min(2h/sk; 5) | min(5h; odległość do krawędzi, kalenicy albo kosza) |
| zadaszenie do 5 m (B4(2)) | min(2h/sk; 5), najwyżej 2b/ls | min(5h; b₁) |

Zasp wyjątkowych w koszach dachów wielopołaciowych nie ma, bo NB1.3 wyłącza B2(1)–(3).

## Nawis i barierki {#edge algo snow}
Nawis (6.3) jest liczony dla A > 300 m i strefy 4 przy każdym okapie, z wyjątkiem attyki wyższej niż śnieg. Siła na barierki (6.4) to $F_s = s b \sin\alpha$, gdzie b to odległość w rzucie od barierki do kalenicy.

=== algo-wind | Jak liczone jest obciążenie wiatrem | wiatr wzór qp ce cpe cpi cscd metoda pn-en 1991-1-4 tarcie
> Od strefy do ciśnienia na każdej części budynku, z ustaleniami polskiego załącznika krajowego.

## Ciśnienie na powierzchni {#base algo wind}
$$w = q_p(z_e) c_{pe} - q_p(z_i) c_{pi}$$

Plus dociska do powierzchni, minus od niej odrywa. Współczynniki zewnętrzne to $c_{pe,10}$, dla pól 10 m² i większych.

## Wartość szczytowa ciśnienia prędkości {#qp algo wind}
$$q_p(z) = c_e(z) q_b, \quad q_b = q_{b,0} (c_{dir} c_{season})^2$$

| Strefa | A ≤ 300 m | powyżej 300 m |
| --- | --- | --- |
| 1 | 22 m/s, 0,30 kN/m² | × [1 + 0,0006(A − 300)]², dla ciśnienia |
| 2 | 26 m/s, 0,42 kN/m² | bez zmian |
| 3 | 22 m/s, 0,30 kN/m² | jak w strefie 1 oraz × (20000 − A)/(20000 + A) |

Współczynnik ekspozycji pochodzi z Tablicy NA.3 opublikowanej normy:

| Teren | ce(z) |
| --- | --- |
| 0 | 3,0 (z/10)^0,17 |
| I | 2,8 (z/10)^0,19 |
| II | 2,3 (z/10)^0,24 |
| III | 1,9 (z/10)^0,26 |
| IV | 1,5 (z/10)^0,29 |

Poniżej zmin i powyżej zmax obowiązują wartości z tych granic.

![Współczynnik ekspozycji według Tablicy NA.3](svg:wind-ce)

## Wzgórza i skarpy {#orography algo wind}
c₀ wynika ze wzorów (A.4)–(A.13) dla nachylenia Φ = H/Lu i położenia x; dla Φ poniżej 0,05 wynosi 1. Współczynnik ekspozycji jest wtedy równy

$$c_e = c_0^2 c_r^2 + c_0 (c_{e,NA} - c_r^2)$$

czyli to wzór (4.8) ze współczynnikiem chropowatości z Tablicy NA.3.

## Ściany i dachy {#zones algo wind}
- **Ściany** – Tablica 7.1, pola A–E z e = min(b; 2h); dla h > b ciśnienie na ścianie nawietrznej zmienia się z wysokością (Rys. 7.4).
- **Dachy płaskie** – Tablica 7.2 dla krawędzi ostrych, attyk, krawędzi zaokrąglonych i mansardowych; pole I z obiema wartościami +0,2 i −0,2.
- **Jedno-, dwu- i czterospadowe** – Tablice 7.3–7.5, interpolacja po kącie, każdy z wariantami ssania i parcia.
- **Wielospadowe** – 7.2.7: pierwsza nawa jak pojedynczy dach, następne z 0,8 albo 0,6 tej wartości.
- **Łuki i kopuły** – Rys. 7.11 i 7.12. Dla wiatru wzdłuż łuku norma nie podaje wartości; program przyjmuje je jak dla dachu dwuspadowego o kącie cięciwy, co jest założeniem twórcy programu.
- **Wiaty** – Tablice 7.6 i 7.7: ciśnienia netto w polach i siła całkowita z jej położeniem.

![Pola dachu płaskiego i ścian, widok z góry](svg:wind-zones)

## Ciśnienie wewnętrzne {#cpi algo wind}
Albo +0,2 i −0,3, albo wartość z Rys. 7.13 dla wskaźnika otworów μ (od 0,35 do −0,5), albo przy ścianie dominującej od 0,75·cpe (otwory dwa razy większe niż gdzie indziej) do 0,90·cpe (trzy razy i więcej).

## Współczynnik konstrukcyjny {#cscd algo wind}
Budynki do 15 m: cₛcd = 1 (6.2(1)a). Wyższe: wzór (6.1) z procedurą 1 Załącznika B, n₁ = 46/h i tłumieniem konstrukcyjnym z Tablicy F.2. Dotyczy sił wypadkowych, a nie ciśnień na pojedynczych powierzchniach.

## Tarcie i attyki {#friction algo wind}
Tarcie (7.5) działa na powierzchnie równoległe do wiatru dalej niż min(2b; 4h) od krawędzi nawietrznej, z cfr = 0,01, 0,02 albo 0,04. Pomija się je, gdy powierzchnie równoległe są najwyżej cztery razy większe od prostopadłych. Attyki według Tablicy 7.9: cp,net 2,1, 1,8, 1,4 i 1,2 w polach A–D.

## Konstrukcje inne niż budynki {#structures algo wind}
Siła wynosi $F_w = c_s c_d c_f q_p(z_e) A_{ref}$ (5.3), ze współczynnikiem siły z punktu normy dla danego kształtu. Wartości z rysunków (7.20, 7.23, 7.27, 7.28, 7.30, 7.33–7.36) odczytano z rysunków normy i interpoluje się je liniowo.

=== algo-imposed | Jak wyznaczane są obciążenia użytkowe | użytkowe wzór redukcja alfa współczynnik dynamiczny bariera metoda pn-en 1991-1-1
> Wartości z tablic, redukcje, wózki widłowe i siła na barierę.

## Wartości z tablic {#values algo imposed}
qk i Qk pochodzą z Tablic 6.2, 6.4, 6.8, 6.10, 6.11 i 6.12; na początku przyjmowana jest wartość podkreślona w normie. Ścianki działowe dodają 0,50, 0,80 albo 1,20 kN/m² według 6.3.1.2(8).

## Redukcje {#reduction algo imposed}
Dla powierzchni A przypadającej na element i dla n kondygnacji nad nim:

$$\alpha_A = \frac{5}{7} \psi_0 + \frac{A_0}{A} \le 1,0 , \quad \alpha_n = \frac{2 + (n-2)\psi_0}{n}$$

gdzie A₀ = 10 m². Dla kategorii C i D αA wynosi co najmniej 0,6. Redukcja obejmuje wartość z Tablicy 6.2 z dodatkiem na ścianki, a nie siłę skupioną Qk.

![αA dla ψ₀ = 0,7](svg:imposed-alpha)

## Wózki widłowe {#forklift algo imposed}
Obciążenie osi mnoży się przez φ = 1,40 dla opon pneumatycznych i 2,00 dla pełnych; siła pozioma to 0,3·Qk. Jednocześnie działa obciążenie równomierne powierzchni.

## Bariery parkingów {#barrier algo imposed}
$$F = \frac{0,5 m v^2}{\delta_c + \delta_b}$$

Dla samochodów do 2500 kg: m = 1500 kg, v = 4,5 m/s, δc = 100 mm, 375 mm nad podłogą. Na podjazdach połowa siły na 610 mm; naprzeciw prostego zjazdu dłuższego niż 20 m siła podwójna.
