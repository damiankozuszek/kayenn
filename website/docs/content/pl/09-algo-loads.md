=== algo-snow | Obciążenie śniegiem | śnieg wzór mu sk ce ct zaspa metoda pn-en 1991-1-3
> Rozdział podaje zależności, według których wyznaczane jest obciążenie dachu śniegiem zgodnie z PN-EN 1991-1-3 i załącznikiem krajowym: obciążenie gruntu, współczynniki kształtu dachu, zaspy trwałe i wyjątkowe, nawisy oraz siły na bariery przeciwśnieżne.

## Zakres i oznaczenia {#scope ref snow}
Obliczenia dotyczą obciążenia charakterystycznego dachów w sytuacji trwałej i przejściowej oraz w sytuacji wyjątkowej spowodowanej zaspami [@ec1-3]. Obciążenie działa pionowo i odnosi się do rzutu poziomego połaci.

^ Oznaczenia
| Symbol | Jednostka | Znaczenie |
| --- | --- | --- |
| $s_k$ | kN/m² | charakterystyczne obciążenie śniegiem gruntu |
| $s$ | kN/m² | obciążenie śniegiem dachu na rzut poziomy |
| $\mu_i$ | – | współczynnik kształtu dachu |
| $C_e$, $C_t$ | – | współczynnik ekspozycji i współczynnik termiczny |
| $A$ | m | wysokość terenu nad poziomem morza |
| $\alpha$ | ° | kąt nachylenia połaci |
| $l_s$ | m | długość zaspy |
| $\gamma$ | kN/m³ | ciężar objętościowy śniegu, 2 kN/m³ |

## Zależność podstawowa {#base algo snow}
Dla sytuacji trwałej i przejściowej obowiązuje wyrażenie (5.1) normy:
$$s = \mu_i C_e C_t s_k$$ {s}
Współczynnik ekspozycji $C_e$ wynosi 0,8 dla terenu wystawionego na działanie wiatru, 1,0 dla terenu normalnego i 1,2 dla terenu osłoniętego (Tablica 5.1). Współczynnik termiczny $C_t$ równa się 1,0; mniejszą wartość według wzoru (NB.1) przyjmuje się tylko dla ogrzewanych budynków z dachem szklanym o współczynniku przenikania ciepła od 1 do 4,5 W/(m²K).

## Obciążenie gruntu {#ground algo snow location}
Wartość $s_k$ zależy od strefy i wysokości terenu. Strefę wyznacza położenie na mapie albo wybór użytkownika.

^ Charakterystyczne obciążenie śniegiem gruntu (Tablica NB.1)
| Strefa | $s_k$ [kN/m²] | Wartość najmniejsza |
| --- | --- | --- |
| 1 | 0,007·A − 1,4 | 0,70 |
| 2 | 0,9 | – |
| 3 | 0,006·A − 0,6 | 1,2 |
| 4 | 1,6 | – |
| 5 | 0,93·exp(0,00134·A) | 2,0 |

## Inny okres powrotu {#return algo snow}
Wartości z mapy odpowiadają okresowi powrotu 50 lat. Dla innego średniego okresu powrotu $n$, nie krótszego niż 5 lat, stosuje się Załącznik D, oparty na rozkładzie Gumbela rocznych maksimów:
$$s_n = s_k \frac{1 - V \frac{\sqrt{6}}{\pi} (\ln(-\ln(1 - 1/n)) + 0,57722)}{1 + 2,5923 V}$$ {sn}
gdzie współczynnik zmienności $V = 0,8 \exp(-0,0006 A)$ pochodzi z załącznika krajowego. Dla $n = 50$ wzór (@sn) daje $s_n = s_k$, co stanowi kontrolę jego zapisu.

## Współczynniki kształtu dachu {#shape algo snow}
Dla połaci, z której śnieg może się zsunąć, współczynnik maleje liniowo od kąta 30° do zera przy 60°. Bariera albo attyka na okapie uniemożliwia zsuwanie i wtedy $\mu_1$ jest nie mniejsze niż 0,8. Przebieg obu współczynników pokazuje (@fig:snow-mu).

^ Współczynniki kształtu i układy obciążenia
| Dach | Punkt | Współczynniki i układy |
| --- | --- | --- |
| jedno- i dwupołaciowy | 5.3.2, 5.3.3 | μ₁ = 0,8 dla α ≤ 30°; 0,8·(60 − α)/30 dla 30° < α < 60°; układy (i)–(iii) z Rys. 5.3 |
| wielopołaciowy | 5.3.4 | (i) μ₁ na połaciach; (ii) μ₂ = 0,8 + 0,8·α/30 dla średniego kąta we wszystkich koszach jednocześnie, najwyżej 1,6; μ₂ = 1,6, gdy α > 60° (NA.9) |
| walcowy | 5.3.5 | μ₃ = 0,2 + 10h/b ≤ 2,0 w części, w której styczna ma nachylenie β ≤ 60°; układ równomierny i dwa lustrzane układy nierównomierne |

![Współczynniki kształtu w zależności od kąta nachylenia połaci](svg:snow-mu)

*Przykład.* Dach dwupołaciowy, α = 35°, strefa 3, A = 300 m, teren normalny. Obciążenie gruntu $s_k = 0,006 · 300 - 0,6 = 1,2$ kN/m², współczynnik $\mu_1 = 0,8 (60 - 35)/30 = 0,667$, stąd $s = 0,667 · 1,2 = 0,80$ kN/m² w układzie (i) i 0,40 kN/m² na jednej z połaci w układach (ii) i (iii).

## Dach przylegający do wyższej budowli {#taller algo snow}
Na dachu niższym (5.3.6) współczynnik przy ścianie jest sumą części od zsuwania śniegu z dachu wyższego i części od działania wiatru, $\mu_2 = \mu_s + \mu_w$. Część od wiatru wynosi
$$\mu_w = \frac{b_1 + b_2}{2h} \le \frac{\gamma h}{s_k}, \quad 0,8 \le \mu_w \le 4$$ {muw}
Zaspa maleje liniowo do wartości $\mu_1 = 0,8$ na długości $l_s = 2h$, ograniczonej do przedziału 5–15 m. Jeżeli dach niższy jest krótszy od zaspy, wartość na jego krawędzi wynika z interpolacji. Część $\mu_s$ pomija się, gdy nachylenie dachu wyższego nie przekracza 15°; powyżej tej granicy połowa całkowitego obciążenia przyległej połaci rozkłada się w trójkąt na długości $l_s$.

![Obciążenie dachu niższego: część od wiatru i od śniegu zsuwającego się](svg:snow-taller)

## Attyki i przeszkody {#obstacle algo snow}
Przy wystających elementach dachu (6.2) współczynnik zaspy jest równy
$$\mu_2 = \frac{\gamma h}{s_k}, \quad 0,8 \le \mu_2 \le 2,0$$ {mu2}
i maleje do 0,8 na długości $l_s = 2h$ (od 5 do 15 m). Attyka wywołuje zaspy wzdłuż wszystkich krawędzi, przy których stoi; w narożu decyduje wartość większa z dwóch. Zaspa wokół przeszkody jest opisana prostokątem podzielonym liniami biegnącymi do naroży przeszkody.

## Zaspy wyjątkowe {#exceptional algo snow}
Zaspy wyjątkowe wyznacza się według Załącznika B z ustaleniami krajowymi NB1.3, NB1.10 i NB1.11. Obciążenie wynosi $s = \mu s_k$, bez współczynników $C_e$ i $C_t$, a poza zaspą przyjmuje się dach bez śniegu. Przypadek należy do wyjątkowej sytuacji obliczeniowej.

^ Zaspy wyjątkowe według Załącznika B
| Miejsce | Współczynnik μ | Długość $l_s$ |
| --- | --- | --- |
| dach przy wyższej budowli (B3) | min(2h/sk; 2b/ls; 8), b – większa z szerokości | min(5h; szerokość dachu niższego; 15 m) |
| attyka na obwodzie dachu płaskiego, przy okapie albo na szczycie (B4) | min(2h/sk; 2b/ls; 8) | min(5h; b₁; 15 m) |
| przeszkoda na dachu (B4(2)) | min(2h/sk; 5) | min(5h; odległość do krawędzi, kalenicy albo kosza) |
| zadaszenie wystające do 5 m (B4(2)) | min(2h/sk; 5), najwyżej 2b/ls | min(5h; b₁) |

Zasp wyjątkowych w koszach dachów wielopołaciowych nie wyznacza się, ponieważ NB1.3 wyłącza stosowanie punktów B2(1)–(3).

## Nawis i bariery przeciwśnieżne {#edge algo snow}
Ciężar nawisu (6.3) wyznacza się dla $A > 300$ m oraz w strefie 4, przy każdym okapie z wyjątkiem osłoniętego attyką wyższą od warstwy śniegu. Siła na barierę na jednostkę jej długości (6.4) wynosi
$$F_s = s b \sin\alpha$$ {fs}
gdzie $b$ jest odległością w rzucie od bariery do następnej bariery albo do kalenicy.

## Ograniczenia {#limits limit snow}
Norma nie obejmuje wysokości powyżej 1500 m ani lokalnych warunków, w których śnieg jest systematycznie nawiewany z otoczenia. Dachy o kształtach innych niż podane w (@fig:snow-mu) i w tablicach można analizować [symulacją zawiewania](algo-cfd-snow), pod warunkiem uzgodnienia wymaganego w punkcie 1.5 normy.

=== algo-wind | Obciążenie wiatrem | wiatr wzór qp ce cpe cpi cscd metoda pn-en 1991-1-4 tarcie
> Rozdział opisuje wyznaczanie oddziaływania wiatru według PN-EN 1991-1-4 z załącznikiem krajowym: od bazowej prędkości wiatru, przez szczytowe ciśnienie prędkości, do ciśnienia na powierzchniach budynku i sił działających na inne konstrukcje.

## Zakres i oznaczenia {#scope ref wind}
Procedura składa się z trzech etapów: (1) ustalenia szczytowego ciśnienia prędkości na podstawie strefy, wysokości i terenu, (2) doboru współczynników ciśnienia albo siły zależnie od kształtu, (3) obliczenia ciśnień, tarcia i sił wypadkowych [@ec1-4].

^ Oznaczenia
| Symbol | Jednostka | Znaczenie |
| --- | --- | --- |
| $v_{b,0}$, $q_{b,0}$ | m/s, kN/m² | podstawowa bazowa prędkość wiatru i odpowiadające jej ciśnienie |
| $q_p(z)$ | kN/m² | szczytowe ciśnienie prędkości na wysokości z |
| $c_e(z)$ | – | współczynnik ekspozycji |
| $c_{pe}$, $c_{pi}$ | – | współczynniki ciśnienia zewnętrznego i wewnętrznego |
| $c_f$ | – | współczynnik siły aerodynamicznej |
| $c_s c_d$ | – | współczynnik konstrukcyjny |
| $z_e$, $z_i$ | m | wysokość odniesienia dla ciśnienia zewnętrznego i wewnętrznego |

## Ciśnienie wypadkowe {#base algo wind}
Ciśnienie na powierzchnię przegrody jest różnicą ciśnień po obu jej stronach (5.1, 5.2):
$$w = q_p(z_e) c_{pe} - q_p(z_i) c_{pi}$$ {w}
Wartość dodatnia oznacza parcie skierowane do powierzchni, ujemna – ssanie. Współczynniki zewnętrzne odpowiadają powierzchni obciążonej co najmniej 10 m² ($c_{pe,10}$); do obliczania małych elementów i łączników, dla których norma podaje $c_{pe,1}$, wartości te nie są przeznaczone.

## Szczytowe ciśnienie prędkości {#qp algo wind}
$$q_p(z) = c_e(z) q_b, \quad q_b = q_{b,0} (c_{dir} c_{season})^2$$ {qp}

^ Bazowe wartości w strefach wiatrowych (Tablica NA.1)
| Strefa | A ≤ 300 m | Ciśnienie dla A > 300 m |
| --- | --- | --- |
| 1 | 22 m/s, 0,30 kN/m² | 0,30·[1 + 0,0006(A − 300)]² |
| 2 | 26 m/s, 0,42 kN/m² | bez zmian |
| 3 | 22 m/s, 0,30 kN/m² | jak w strefie 1, z mnożnikiem (20000 − A)/(20000 + A) |

Współczynnik kierunkowy $c_{dir}$ pochodzi z Tablicy NA.2 dla wybranego sektora 30° albo wynosi 1,0, gdy orientacja budynku nie jest znana. Współczynnik ekspozycji przyjmuje się z Tablicy NA.3.

^ Współczynnik ekspozycji (Tablica NA.3)
| Kategoria terenu | $c_e(z)$ |
| --- | --- |
| 0 – morze, wybrzeże otwarte | 3,0·(z/10)^0,17 |
| I – jeziora, teren płaski bez przeszkód | 2,8·(z/10)^0,19 |
| II – niska roślinność, pojedyncze przeszkody | 2,3·(z/10)^0,24 |
| III – przedmieścia, lasy, wsie | 1,9·(z/10)^0,26 |
| IV – zwarta zabudowa miejska | 1,5·(z/10)^0,29 |

Poza przedziałem od $z_{min}$ do $z_{max}$ obowiązują wartości z jego granic.

![Współczynnik ekspozycji według Tablicy NA.3](svg:wind-ce)

*Przykład.* Strefa 1, A = 200 m, teren kategorii III, budynek o wysokości 10 m, kierunek dowolny: $c_e = 1,9$, $q_p = 1,9 · 0,30 = 0,57$ kN/m².

## Orografia i wpływ otoczenia {#orography algo wind}
Dla wzniesień i skarp współczynnik orografii $c_0$ wynika ze wzorów (A.4)–(A.13) jako funkcja nachylenia $\Phi = H/L_u$ i położenia $x$ względem szczytu; przy $\Phi < 0,05$ wynosi 1. Ponieważ załącznik krajowy podaje współczynnik ekspozycji dla terenu płaskiego, wpływ orografii wprowadza się do wyrażenia (4.8) w postaci
$$c_e = c_0^2 c_r^2 + c_0 (c_{e,NA} - c_r^2)$$ {ceo}
gdzie $c_r$ jest współczynnikiem chropowatości z Tablicy NA.3, a $c_{e,NA}$ współczynnikiem ekspozycji z tej samej tablicy. Pierwszy składnik opisuje średnie ciśnienie prędkości, drugi jego część turbulentną.

Dodatkowo uwzględnia się, na żądanie: teren gładszej kategorii od strony nawietrznej (NA.16), sąsiedztwo budynku ponad dwukrotnie wyższego od otoczenia (A.4) oraz wysokość przemieszczenia $h_{dis}$ w gęstej zabudowie kategorii IV (A.5).

## Współczynniki ciśnienia zewnętrznego {#zones algo wind}
Podział na pola zależy od wymiaru $e = min(b; 2h)$, gdzie $b$ jest wymiarem prostopadłym do kierunku wiatru, a $h$ wysokością budynku (@fig:wind-zones).

^ Źródła współczynników ciśnienia zewnętrznego
| Powierzchnia | Podstawa | Uwagi |
| --- | --- | --- |
| ściany | Tablica 7.1 | pola A–E; dla h > b ciśnienie na ścianie nawietrznej zmienia się z wysokością (Rys. 7.4) |
| dach płaski | Tablica 7.2 | krawędzie ostre, z attyką, zaokrąglone i mansardowe; pole I z wartościami +0,2 i −0,2 |
| dach jedno-, dwu- i czterospadowy | Tablice 7.3–7.5 | interpolacja liniowa względem kąta; osobne warianty ssania i parcia |
| dach wielospadowy | 7.2.7 | pierwsza nawa jak dach pojedynczy, następne z mnożnikiem 0,8 albo 0,6 |
| dach łukowy, kopuła | Rys. 7.11, 7.12 | wartości odczytane z wykresów normy |
| wiaty | Tablice 7.6, 7.7 | ciśnienie wypadkowe w polach i siła całkowita wraz z jej położeniem |

Dla wiatru równoległego do tworzących dachu łukowego norma nie podaje współczynników. Przyjmuje się wartości dachu dwuspadowego o kącie nachylenia cięciwy, co stanowi założenie twórcy programu.

![Pola ciśnienia zewnętrznego dachu płaskiego i ścian w rzucie](svg:wind-zones)

## Ciśnienie wewnętrzne {#cpi algo wind}
Zgodnie z 7.2.9 stosuje się jedną z trzech metod:
- gdy rozkład otworów nie jest znany – wartość mniej korzystną z pary $c_{pi} = +0,2$ i $c_{pi} = -0,3$,
- gdy znany jest wskaźnik otworów $\mu$, czyli stosunek powierzchni otworów w ścianach o ujemnym $c_{pe}$ do powierzchni wszystkich otworów – wartość z Rys. 7.13, w granicach od +0,35 do −0,5,
- gdy jedna ze ścian jest dominująca – od $0,75 c_{pe}$ przy dwukrotnej do $0,90 c_{pe}$ przy co najmniej trzykrotnej przewadze powierzchni jej otworów.

## Współczynnik konstrukcyjny {#cscd algo wind}
Dla budynków o wysokości do 15 m przyjmuje się $c_s c_d = 1$ (6.2(1)a). Dla wyższych stosuje się wyrażenie (6.1):
$$c_s c_d = \frac{1 + 2 k_p I_v(z_s) \sqrt{B^2 + R^2}}{1 + 7 I_v(z_s)}$$ {cscd}
gdzie $k_p$ jest współczynnikiem wartości szczytowej, $I_v$ intensywnością turbulencji, $B^2$ odpowiedzią pozarezonansową, a $R^2$ odpowiedzią rezonansową. Składniki wyznacza się procedurą 1 z Załącznika B, z częstotliwością $n_1 = 46/h$ dla budynków i tłumieniem konstrukcyjnym z Tablicy F.2. Współczynnik odnosi się do sił wypadkowych, a nie do ciśnień na pojedyncze przegrody.

## Tarcie i attyki {#friction algo wind}
Siły tarcia (7.5) działają na powierzchnie równoległe do wiatru w odległości większej niż $min(2b; 4h)$ od krawędzi nawietrznej, ze współczynnikiem $c_{fr}$ równym 0,01 (powierzchnia gładka), 0,02 (szorstka) albo 0,04 (bardzo szorstka). Pomija się je, gdy łączne pole powierzchni równoległych nie przekracza czterokrotności pola powierzchni prostopadłych. Attyki oblicza się jak ściany wolno stojące (Tablica 7.9), ze współczynnikiem $c_{p,net}$ równym 2,1, 1,8, 1,4 i 1,2 w polach A–D.

## Konstrukcje inne niż budynki {#structures algo wind}
Siłę wypadkową oblicza się z wyrażenia (5.3):
$$F_w = c_s c_d c_f q_p(z_e) A_{ref}, \quad c_f = c_{f,0} \psi_r \psi_\lambda$$ {fw}
gdzie $c_{f,0}$ jest współczynnikiem siły elementu o nieskończonej smukłości, $\psi_r$ uwzględnia zaokrąglenie naroży, a $\psi_\lambda$ wpływ swobodnych końców (7.13). Dla walców kołowych $c_{f,0}$ zależy od liczby Reynoldsa i chropowatości powierzchni. Wartości podane w normie wyłącznie graficznie (Rys. 7.20, 7.23, 7.27, 7.28, 7.30, 7.33–7.36) odczytano z rysunków i interpoluje się je liniowo.

## Ograniczenia {#limits limit wind}
Nie uwzględnia się wpływu budynków sąsiednich na przepływ (4.3.4), interferencji, wzbudzania wirowego ani galopowania. Procedura 2 z Załącznika C i wykresy z Załącznika D nie są stosowane. Kształty nieopisane w normie można analizować [symulacją opływu](algo-cfd-wind).

=== algo-imposed | Obciążenia użytkowe | użytkowe wzór redukcja alfa współczynnik dynamiczny bariera metoda pn-en 1991-1-1
> Rozdział podaje podstawy przyjmowania wartości charakterystycznych obciążeń użytkowych według PN-EN 1991-1-1, zasady ich redukcji oraz obliczania obciążeń od pojazdów i sił na bariery.

## Wartości charakterystyczne {#values algo imposed}
Obciążenie równomierne $q_k$ i skupione $Q_k$ przyjmuje się z Tablic 6.2, 6.4, 6.8, 6.10, 6.11 i 6.12 [@ec1-1] zależnie od kategorii użytkowania. Jeżeli norma podaje przedział, wartością wyjściową jest zalecana, w normie podkreślona. Obciążenie $Q_k$ służy do sprawdzeń lokalnych i nie działa jednocześnie z $q_k$.

Przestawne ścianki działowe zastępuje się obciążeniem równomiernym według 6.3.1.2(8).

^ Obciążenie zastępcze od ścianek działowych
| Ciężar ścianki na metr długości | Obciążenie zastępcze |
| --- | --- |
| do 1,0 kN/m | 0,5 kN/m² |
| do 2,0 kN/m | 0,8 kN/m² |
| do 3,0 kN/m | 1,2 kN/m² |

## Współczynniki redukcyjne {#reduction algo imposed}
Prawdopodobieństwo pełnego obciążenia całej powierzchni maleje z jej wielkością i z liczbą kondygnacji. Dla elementu o powierzchni przypadającej $A$ oraz dla słupa lub ściany obciążonych z $n > 2$ kondygnacji tej samej kategorii:
$$\alpha_A = \frac{5}{7} \psi_0 + \frac{A_0}{A} \le 1,0$$ {aA}
$$\alpha_n = \frac{2 + (n-2)\psi_0}{n}$$ {an}
gdzie $A_0 = 10$ m². Dla kategorii C i D współczynnik (@aA) jest nie mniejszy niż 0,6. Redukcja obejmuje wartość z Tablicy 6.2 łącznie z dodatkiem na ścianki działowe; nie dotyczy siły $Q_k$. Jeżeli obciążenie użytkowe jest oddziaływaniem towarzyszącym i występuje ze współczynnikiem $\psi_0$, nie wolno jednocześnie stosować $\alpha_n$ (3.3.2(2)).

![Współczynnik redukcyjny ze względu na powierzchnię dla ψ₀ = 0,7](svg:imposed-alpha)

*Przykład.* Podciąg w budynku biurowym (kategoria B, $\psi_0 = 0,7$) zbierający obciążenie z 40 m²: $\alpha_A = 0,5 + 10/40 = 0,75$. Słup pod pięcioma stropami: $\alpha_n = (2 + 3 · 0,7)/5 = 0,82$.

## Wózki widłowe {#forklift algo imposed}
Pionowe obciążenie osi wózka klasy FL1–FL6 zwiększa się współczynnikiem dynamicznym $\varphi = 1,40$ dla opon pneumatycznych i $\varphi = 2,00$ dla opon pełnych (6.3.2.3):
$$Q_{k,dyn} = \varphi Q_k$$ {fl}
Siła pozioma od przyspieszania i hamowania wynosi $0,3 Q_k$. Poza obrysem wózka działa jednocześnie obciążenie równomierne właściwe dla powierzchni.

## Siły na bariery {#barrier algo imposed}
Załącznik B podaje siłę poziomą od uderzenia pojazdu o masie $m$ i prędkości $v$, rozłożoną na długości 1,5 m bariery:
$$F = \frac{0,5 m v^2}{\delta_c + \delta_b}$$ {barrier}
gdzie $\delta_c$ jest odkształceniem pojazdu, a $\delta_b$ bariery. Dla pojazdów o masie do 2500 kg przyjmuje się $m = 1500$ kg, $v = 4,5$ m/s i $\delta_c = 100$ mm; siła działa 375 mm nad podłogą. Dla bariery sztywnej ($\delta_b = 0$) wzór (@barrier) daje $F = 152$ kN, a wartość charakterystyczna normy wynosi 150 kN. Na rampach przyjmuje się połowę siły na wysokości 610 mm, a naprzeciw prostych zjazdów dłuższych niż 20 m – siłę podwojoną.
