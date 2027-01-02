=== algo-cfd-wind | Wiatr z symulacji – metoda | cfd lattice boltzmann kumulanty les turbulencja siatka obszar ciśnienie szczytowe algorytm
> Opływ porywistego powietrza wokół modelu i droga od niego do obciążenia statycznego.

## Symulacja powietrza {#flow algo cfd wind}
Powietrze jest podzielone na sześcienne komórki. W każdej program śledzi 27 grup cząstek, które przechodzą do sąsiadów i się zderzają; razem zachowują się jak powietrze (metoda siatkowa Boltzmanna D3Q27 z kumulantami, Geier i in. 2015). Duże wiry są liczone, a mniejsze od komórki zastępuje dodatkowa lepkość (symulacja dużych wirów, stała Smagorinsky'ego 0,08).

Budynek otaczają dwie gęstsze siatki, a trzecia leży przy samych ścianach. Uwzględniana jest prawdziwa odległość ściany od środka komórki, więc ściany ukośne nie są schodkami.

![Obszar symulacji w przekroju](svg:cfd)

## Wiatr, który napływa {#inflow algo cfd wind}
Średnia prędkość i turbulencja odpowiadają PN-EN 1991-1-4 dla wybranego terenu: $v_m(z) = c_r(z) v_b$ oraz $I_v(z)$ według (4.7). Porywy powstają z widma von Kármána ze skalą długości z Załącznika B. Porywy większe od symulowanej przestrzeni są dodawane później według teorii quasi-statycznej (Asghari Mooneghi i in. 2016).

## Od ciśnienia do obciążenia {#peak algo cfd wind loads}
W każdym miejscu program wyznacza średnią i odchylenie standardowe ciśnienia w czasie. Obciążenie wynosi

$$w = \bar{p} \pm 3,5 \sigma_p$$

zgodnie z normą, w której $1 + 7 I_v = 1 + 2 \cdot 3,5 I_v$. Znak ma większa wartość bezwzględna. Ekstrema w różnych miejscach nie zdarzają się w tej samej chwili, więc ich suma jest dla całego budynku po stronie bezpiecznej. Dla zamkniętego budynku dodawane jest ciśnienie wewnętrzne +0,2 i −0,3.

## Odsłonięte pręty {#bars algo cfd wind bar}
Pręt kratownicy jest cieńszy od komórki, więc zwalnia powietrze siłą równą swojemu oporowi; osłanianie prętów przez inne wynika wtedy z opływu. Współczynnik oporu pochodzi z PN-EN 1991-1-4, 7.6, 7.7 i 7.9, zależnie od przekroju, bez zmniejszenia ze względu na smukłość.

## Siatka i czas {#grid concept cfd}
| Dokładność | Komórek na wysokość | Komórek wzdłuż modelu przy ścianach, co najmniej | Czas uśredniania [h/U] |
| --- | --- | --- | --- |
| szybka | 9 | 26 | 25 |
| zwykła | 13 | 36 | 40 |
| dokładna | 18 | 56 | 60 |
| najdokładniejsza | 26 | 84 | 60 |

h/U to czas, w którym wiatr pokonuje drogę równą wysokości budynku.

## Podstawa każdej wielkości {#basis ref cfd wind codes}
Tabela mówi, co pochodzi z normy albo publikacji, a co jest założeniem twórcy programu. Wartości zależne od obliczeń (strefa, ciśnienie, wymiary) są przykładem; raport Twoich obliczeń podaje własne.

@@basis wind

=== algo-cfd-snow | Śnieg z symulacji – metoda | zaspa symulacja prędkość tarcia wywiewanie nawiewanie cfd algorytm
> Jak wiatr przenosi śnieg, który spadł, i gdzie go zostawia.

## Układ równomierny {#even algo cfd snow}
Bez wiatru śnieg leży jak w normie: $s = \mu_1(\alpha) s_k$, a bez barierek zsuwa się ze stromych połaci. Śnieg z wyższego dachu ląduje na niższym.

## Przenoszenie śniegu {#drift algo cfd snow}
Obliczony wiatr daje tarcie przy powierzchni dachu. Gdy prędkość tarcia przekracza 0,2 m/s, wiatr porywa śnieg; ilość przenoszonego śniegu wynika z Pomeroya i Graya (1990), uśredniona po porywach. Tam, gdzie wiatr zwalnia – za krawędzią, za kalenicą, przy ścianie – śnieg zostaje. Ze śniegu przeniesionego przez krawędź połowa zostaje w osłoniętym miejscu za nią.

## Kształt zaspy {#shape algo cfd snow}
Śnieg wypełnia osłonięte miejsce od najgłębszego punktu, stopy ściany albo kosza, z nachyleniem 1:4. Zaspa nie jest wyższa od tego, co ją osłania. Ciężar zawianego śniegu to 2 kN/m³.

![Śnieg z wyższego dachu wypełnia osłonięte miejsce](svg:snow-shelter)

## Wiatr podczas opadu {#speed algo cfd snow}
Program próbuje średnich prędkości od 4 do 10 m/s i zostawia tę, która gromadzi w zaspach najwięcej śniegu. Gdy przy innej prędkości któraś zaspa jest wyższa o ponad 15 %, powstaje drugi przypadek.

## Porównanie z normą {#compare concept cfd snow validation}
Największe s/sk w naszych próbach przy wietrze do 10 m/s:

| Dach | Symulacja | Współczynnik kształtu z normy |
| --- | --- | --- |
| przy wyższej budowli | 2,4 | 2,75 |
| za attykami | 2,15 | 2,0 |
| kosz | 1,7 | 1,6 |
| łuk | 2,2 | 2,0 |
| przy przeszkodzie | 1,75 | 2,0 |
| za kalenicą 30° | 1,75 | 0,8 |

Ostatni wiersz pokazuje prawdziwą różnicę: norma nie przewiduje zaspy za kalenicą.

## Podstawa każdej wielkości {#basis ref cfd snow codes}
Wartości zależne od obliczeń są przykładem; raport Twoich obliczeń podaje własne.

@@basis snow
