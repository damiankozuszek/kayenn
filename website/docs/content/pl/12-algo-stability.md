=== algo-buckling | Wyboczenie i drgania – metoda | zagadnienie własne sztywność geometryczna mnożnik krytyczny alfa cr częstotliwość macierz mas lanczos algorytm
> Rozdział przedstawia dwa zagadnienia własne rozwiązywane z macierzą sztywności konstrukcji: wyboczenie liniowe i drgania swobodne, a także sposób wyznaczania długości wyboczeniowych prętów z postaci wyboczenia.

## Wyboczenie liniowe {#buckling algo buckling}
Siły wewnętrzne od przypadku obciążenia lub kombinacji zmieniają sztywność konstrukcji. W liniowej teorii stateczności wpływ ten jest proporcjonalny do obciążenia i opisuje go macierz sztywności geometrycznej $\mathbf{K}_G$. Dla pręta z siłą osiową $N$ wynika ona z pracy tej siły na ugięciu $w$:
$$\delta W_G = \int_0^L N \frac{dw}{dx} \frac{d \delta w}{dx} dx$$ {kg}
a dla płyt – analogicznie z pracy sił membranowych $n_x$, $n_y$, $n_{xy}$. Konstrukcja traci stateczność przy takim mnożniku obciążenia $\alpha$, dla którego ugięcie $\mathbf{v} \ne \mathbf{0}$ istnieje bez przyrostu obciążenia:
$$(\mathbf{K} + \alpha \mathbf{K}_G) \mathbf{v} = \mathbf{0}$$ {buck}
Najmniejsza wartość dodatnia jest mnożnikiem krytycznym $\alpha_{cr}$. Najmniejsze wartości własne wyznacza się blokową metodą Lanczosa [@grimes] w iloczynie skalarnym macierzy $\mathbf{K}$, z pełną ortogonalizacją wektorów. Pręty, płyty i bryły uczestniczą w obliczeniach jednocześnie, dlatego wyboczenie miejscowe płyt i ogólne wyboczenie konstrukcji pojawiają się na jednej liście postaci.

Siły pochodzą ze statyki liniowej. W modelu z cięgnami korzysta się ze stanu danej kombinacji, z pominięciem cięgien luźnych.

^ Interpretacja mnożnika krytycznego (PN-EN 1993-1-1, 5.2.1)
| Wartość | Znaczenie |
| --- | --- |
| $\alpha_{cr} < 1$ | konstrukcja traci stateczność przed osiągnięciem pełnego obciążenia |
| $1 \le \alpha_{cr} < 10$ | należy uwzględnić efekty drugiego rzędu |
| $\alpha_{cr} \ge 10$ | w analizie sprężystej efekty drugiego rzędu można pominąć |

*Sprawdzenie.* Dla płyty swobodnie podpartej, równomiernie ściskanej w jednym kierunku, naprężenie krytyczne wynosi
$$\sigma_{cr} = k_\sigma \frac{\pi^2 E}{12 (1 - \nu^2)} \left(\frac{t}{b}\right)^2, \quad k_\sigma = 4$$ {plate}
Dla stali i $t/b$ = 1/100 daje to 75,9 MPa. Program odtwarza współczynnik z błędem poniżej 1 %, a siłę Eulera słupa – dokładnie.

> Mnożnik krytyczny jest górnym oszacowaniem nośności. Imperfekcje i uplastycznienie zmniejszają nośność rzeczywistą, którą wyznaczają procedury normowe dla [stali](algo-steel#buckling) i [drewna](algo-timber#stability).

## Drgania swobodne {#modal algo modal}
Nietłumione drgania swobodne konstrukcji spełniają równanie
$$(\mathbf{K} - \omega^2 \mathbf{M}) \mathbf{v} = \mathbf{0}, \quad f = \frac{\omega}{2\pi}$$ {modal}
Macierz mas jest konsystentna, to znaczy wyznaczona z tymi samymi funkcjami kształtu co sztywność:
$$\mathbf{M}_e = \int_{V_e} \rho \mathbf{N}^T \mathbf{N} dV$$ {mass}
Obejmuje elementy oraz wybrane obciążenia działające w dół, podzielone przez $g$ = 9,81 m/s² i pomnożone przez współczynniki podane przez użytkownika. Tłumienia nie uwzględnia się, a sztywność odpowiada konstrukcji nieobciążonej; wpływ sił osiowych na częstotliwość jest zatem pominięty.

*Sprawdzenie.* Dla belki swobodnie podpartej o masie równomiernie rozłożonej
$$f_1 = \frac{\pi}{2} \sqrt{\frac{E I}{m L^4}} \approx \frac{17,8}{\sqrt{\delta}}$$ {f1}
gdzie $\delta$ jest ugięciem w milimetrach pod ciężarem tej masy. Ugięciu 10 mm odpowiada 5,6 Hz. Zależność ta pozwala szybko skontrolować masy i podpory w modelu.

Postać drgań nie ma skali. Jej obraz jest znormalizowany i nie przypisuje się mu wartości sił.

## Długości wyboczeniowe prętów {#lengths algo buckling steel timber}
W wymiarowaniu prętów stalowych i drewnianych krytyczną siłę osiową wyznacza się z zachowania całej konstrukcji (PN-EN 1993-1-1, 5.2.2(8)), a nie z założonych warunków na końcach pręta. Dla każdej kombinacji stanu granicznego nośności:

1. wyznacza się siły od kombinacji; cięgna wyłączone z pracy pozostają bez sztywności,
2. oblicza się kolejne postacie (@buck), do mnożnika 25; powyżej tej wartości pręt jest ściskany siłą mniejszą niż 4 % siły krytycznej i wyboczenie można pominąć (6.3.1.2(4)),
3. każdemu prętowi przypisuje się pierwszą postać, w której praca jego własnej siły osiowej stanowi co najmniej 10 % pracy jego zginania,
4. oblicza się siłę krytyczną i długość wyboczeniową:
$$N_{cr} = \alpha_{cr} N, \quad L_{cr} = \pi \sqrt{\frac{EI}{\alpha_{cr} N}}$$ {lcr}

Krok 3 oddziela pręty ulegające wyboczeniu od prętów jedynie zginanych przez sąsiednie. Granica 10 % jest założeniem twórcy programu.

![Długość wyboczeniowa zależy od zamocowania i przesuwu końców](svg:lcr)

Jeżeli w danej postaci końce pręta przesuwają się poprzecznie, długość nie ma górnej granicy i może wielokrotnie przekraczać długość pręta. W pozostałych postaciach ogranicza ją odległość między miejscami, w których pręt jest trzymany. Współczynnik wpisany przez użytkownika zastępuje całe postępowanie i mnoży tę odległość.

Ponieważ długości dla postaci przechyłowych zawierają wpływ przemieszczeń węzłów, siły wewnętrzne przyjmuje się według teorii pierwszego rzędu, zgodnie z punktem 5.2.2(8).

=== algo-fields | Ciepło i woda – metoda | równanie przewodnictwa konwekcja promieniowanie fourier darcy filtracja swobodne zwierciadło nieustalony algorytm
> Rozdział opisuje obliczanie pól temperatury i filtracji wody w gruncie oraz przenoszenie ich wyników do analizy konstrukcji.

## Wspólne równanie {#scope concept heat water}
Przewodzeniem ciepła i filtracją wody rządzi to samo równanie:
$$C \frac{\partial \varphi}{\partial t} = \nabla \cdot (k \nabla \varphi) + Q$$ {field}
^ Znaczenie wielkości
| Symbol | Ciepło | Woda w gruncie |
| --- | --- | --- |
| $\varphi$ | temperatura T [°C] | wysokość hydrauliczna h [m] |
| $k$ | współczynnik przewodzenia λ [W/(m·K)] | współczynnik filtracji [m/s] |
| $C$ | pojemność cieplna ρc [J/(m³·K)] | 0 (przepływ ustalony) |
| $Q$ | źródło ciepła [W/m³] | dopływ [1/s] |
| strumień | $q = -\lambda \nabla T$ (Fourier) | $v = -k \nabla h$ (Darcy) |

Równanie rozwiązuje się na tej samej siatce co konstrukcję, z jedną niewiadomą w węźle i funkcjami kształtu elementów konstrukcji.

## Ciepło {#heat algo heat temperature}
Równanie ma postać
$$\rho c \frac{\partial T}{\partial t} = \nabla \cdot (\lambda \nabla T) + Q$$ {heat}
^ Warunki na powierzchniach
| Warunek | Zależność |
| --- | --- |
| zadana temperatura | $T = T_0(t)$ |
| wymiana z otoczeniem | $q = h (T_a - T)$ |
| promieniowanie, po podaniu emisyjności | $q = \varepsilon \sigma (T_a^4 - T^4)$, temperatury w kelwinach |
| zadany strumień | $q = q_0(t)$ |
| brak warunku | $q = 0$, izolacja |

Współczynnik $h$ jest odwrotnością oporu przejmowania ciepła; w fizyce budowli $h$ = 25 W/(m²K) na zewnątrz i około 7,7 W/(m²K) na wewnętrznej powierzchni ściany. Wartości $\lambda$ i $c$ pochodzą z [@iso10456] lub są podawane przez użytkownika i nie zależą od temperatury.

Płyty mają w węźle dwie niewiadome: temperaturę średnią i połowę różnicy między powierzchniami. Otrzymuje się w ten sposób zarówno ogrzanie płyty, jak i gradient, który ją zgina, bez dzielenia grubości na elementy.

**Przepływ w czasie** całkuje się dwuetapową, diagonalnie niejawną metodą Rungego–Kutty drugiego rzędu, SDIRK2 [@alexander]:
$$(\mathbf{C} + \gamma \Delta t \mathbf{K}) \mathbf{k}_i = \mathbf{Q} - \mathbf{K} \mathbf{T}_i, \quad \gamma = 1 - \frac{1}{\sqrt{2}}$$ {sdirk}
gdzie $\mathbf{k}_i$ jest szybkością zmian w etapie $i$. Oba etapy mają tę samą macierz, rozkładaną jeden raz. Metoda jest stabilna dla każdego kroku czasu i tłumi oscylacje, które pojawiają się po nagłej zmianie temperatury.

![Temperatura w ścianie z płytą balkonu](heat)

*Przykład.* Ściana betonowa grubości 0,20 m ($\lambda$ = 2,3) z izolacją 0,15 m ($\lambda$ = 0,035) ma opór $0,13 + 0,20/2,3 + 0,15/0,035 + 0,04 = 4,54$ m²K/W. Przy +20 °C wewnątrz i −20 °C na zewnątrz strumień wynosi $40/4,54 = 8,8$ W/m², a powierzchnia wewnętrzna ma temperaturę $20 - 8,8 · 0,13 = 18,9$ °C. W przepływie jednokierunkowym program odtwarza ten wynik dokładnie.

## Woda w gruncie {#seep algo water}
Filtrację ustaloną opisuje prawo Darcy'ego wraz z warunkiem ciągłości przepływu:
$$\nabla \cdot (k \nabla h) = 0, \quad h = z + \frac{p}{\gamma_w}$$ {seep}
gdzie $p$ jest ciśnieniem wody w porach, a $\gamma_w$ = 10 kN/m³. Współczynnik filtracji może być inny w kierunku pionowym.

Położenie swobodnego zwierciadła nie jest znane. Wyznacza się je na niezmiennej siatce [@bathekh]: tam, gdzie obliczone ciśnienie jest ujemne, grunt leży powyżej wody, a jego przepuszczalność zmniejsza się do jednej tysięcznej. Rozkład przepuszczalności aktualizuje się, aż będzie zgodny z ciśnieniami. Na powierzchniach, którymi woda może wypływać, warunek $h = z$ obowiązuje w miejscach wypływu, a poza nimi powierzchnia jest zamknięta; podział ten również znajduje się iteracyjnie.

![Poziom wody i swobodne zwierciadło w zaporze](seep)

*Sprawdzenie.* Przepływ przez zaporę prostokątną o pionowych ścianach wynosi według Dupuita $q = k (h_1^2 - h_2^2) / (2 L)$; wynik programu jest z nim zgodny z dokładnością 2,5 %.

Analiza dotyczy przepływu ustalonego. Zmian w czasie i strefy kapilarnej nie uwzględnia się.

## Działanie na konstrukcję {#action algo loads heat water}
Zmiana temperatury $\Delta T$ wywołuje odkształcenia swobodne $\alpha \Delta T$. Naprężenia powstają wskutek ich skrępowania:
$$\mathbf{\sigma} = \mathbf{D} (\mathbf{\varepsilon} - \alpha \Delta T \mathbf{m})$$ {thermal}
gdzie $\mathbf{m}$ zawiera jedynki dla odkształceń liniowych i zera dla postaciowych. W konstrukcji statycznie wyznaczalnej siły są zerowe i występują tylko przemieszczenia. W elemencie całkowicie skrępowanym $\sigma = -E \alpha \Delta T$; dla betonu ($E$ = 33 GPa, $\alpha = 10^{-5}$) ochłodzenie o 10 K daje rozciąganie 3,3 MPa, większe od średniej wytrzymałości na rozciąganie betonu C30/37.

Ciśnienie filtrującej wody działa w gruncie jako obciążenie objętościowe. Pokazywane naprężenia są wtedy efektywne, $\sigma' = \sigma + p$ przy rozciąganiu dodatnim.

=== algo-slope | Zbocza – metoda | redukcja wytrzymałości bishop uproszczona okrąg poślizgu współczynnik stateczności woda ciśnienie porowe algorytm
> Rozdział opisuje wyznaczanie współczynnika stateczności zbocza dwiema niezależnymi metodami: redukcji wytrzymałości w modelu elementów skończonych oraz uproszczoną metodą Bishopa.

## Zakres i oznaczenia {#scope ref slope}
Analiza dotyczy pionowego przekroju o jednostkowej szerokości w płaskim stanie odkształcenia.

^ Oznaczenia
| Symbol | Znaczenie |
| --- | --- |
| $c$, $\varphi$, $\psi$ | spójność, kąt tarcia i kąt dylatancji |
| $c_u$ | wytrzymałość na ścinanie bez odpływu |
| $F$ | współczynnik stateczności |
| $W$, $b$, $\alpha$ | ciężar paska, jego szerokość i nachylenie podstawy |
| $u$ | ciśnienie wody w porach |

Współczynnik stateczności jest liczbą, przez którą należałoby podzielić wytrzymałość gruntu, aby doprowadzić zbocze do granicy zniszczenia. Obie metody używają tej samej definicji, więc ich wyniki można porównywać bezpośrednio.

## Redukcja wytrzymałości {#srm algo slope}
Przekrój dzieli się na trójkąty sześciowęzłowe o trzech punktach całkowania; grunt jest sprężysty, idealnie plastyczny, z [warunkiem Coulomba–Mohra](algo-nonlinear#mohr). Ciężar gruntu i obciążenia działają w całości, a wytrzymałość jest zmniejszana:
$$c_F = \frac{c}{F}, \quad \varphi_F = \arctan \frac{\tan\varphi}{F}$$ {srm}
Równowagi szuka się dla coraz większych $F$. Największa wartość, przy której ona istnieje, jest współczynnikiem stateczności [@griffiths]. Przedział między ostatnią równowagą a pierwszym zniszczeniem połowi się do dokładności 0,5 %.

Kształtu i położenia powierzchni poślizgu nie zakłada się z góry. W wynikach pojawia się ona jako pasmo dużych odkształceń postaciowych.

Powolną zbieżność odróżnia się od rzeczywistego zniszczenia na podstawie przemieszczeń: zniszczenie stwierdza się, gdy stają się one wielokrotnie większe niż w ciele sprężystym i nadal rosną. Moduły sprężystości wpływają na przemieszczenia, lecz nie na współczynnik stateczności. Domyślnie przyjmuje się $\psi = 0$, co jest założeniem po stronie bezpiecznej.

## Metoda Bishopa {#bishop algo slope}
Niezależnie szuka się najniekorzystniejszej kołowej powierzchni poślizgu uproszczoną metodą Bishopa [@bishop]. Masę zsuwającą się dzieli się na pionowe paski. Z równowagi momentów względem środka okręgu oraz sił pionowych w każdym pasku wynika
$$F = \frac{\sum [c b + (W - u b) \tan\varphi] / m_\alpha}{\sum W \sin\alpha}, \quad m_\alpha = \cos\alpha + \frac{\sin\alpha \tan\varphi}{F}$$ {bishop}
Współczynnik $F$ występuje po obu stronach (@bishop); wyznacza się go metodą kolejnych podstawień.

Okręgi określają dwa punkty na powierzchni terenu i strzałka łuku. Najpierw bada się regularną siatkę takich okręgów (80 × 80 par punktów, 24 strzałki), a następnie najlepsze z nich poprawia przeszukiwaniem wzorcowym. Poślizgi krótsze niż 2,5 % szerokości przekroju pomija się.

![Okrąg poślizgu podzielony na paski](svg:bishop)

Jeżeli wyniki metod różnią się o więcej niż 10 %, pojawia się komunikat. Typowymi przyczynami są powierzchnia poślizgu różna od okręgu, np. wzdłuż słabej warstwy, albo płytki poślizg przypowierzchniowy, zbyt drobny dla danej siatki.

## Woda {#water algo slope water}
Poniżej zwierciadła wody grunt ma ciężar objętościowy w stanie nasyconym, a ciśnienie w porach jest hydrostatyczne:
$$u = \gamma_w h_w, \quad \sigma' = \sigma - u$$ {pore}
gdzie $h_w$ jest głębokością pionową poniżej zwierciadła, a naprężenia są dodatnie przy ściskaniu. Woda stojąca nad terenem obciąża jego powierzchnię. W warstwach bez odpływu stosuje się naprężenia całkowite oraz $c_u$ przy $\varphi = 0$. Ciśnień z [analizy filtracji](algo-fields#seep) nie przenosi się tutaj.

## Gwoździe, geosyntetyki i kotwy {#ties algo slope}
Zbrojenie gruntu przenosi wyłącznie rozciąganie. Największa siła w danym miejscu jest najmniejszą z wartości: nośności na rozciąganie $R_d$, oporu na wyciąganie od strony zbocza i oporu na wyciąganie od strony głębszego końca. Element z głowicą oraz każda kotwa są zamocowane przy powierzchni, dlatego pierwszy z warunków wyciągania ich nie dotyczy. Dla geosyntetyku opór na wyciąganie na jednostkę długości wynosi
$$T = 2 k (\sigma'_v \tan\varphi + c)$$ {pullout}
gdzie $k$ = 0,67, jeżeli nie podano innej wartości (założenie twórcy programu). Nośności są wartościami obliczeniowymi podanymi przez użytkownika i nie dzieli się ich przez $F$.

W metodzie Bishopa siła działa w miejscu, w którym okrąg przecina zbrojenie; w modelu elementów skończonych zbrojenie jest prętem zanurzonym w elementach.

## Eurokod 7 {#ec7 algo slope}
Stateczność ogólną sprawdza się według podejścia obliczeniowego 3, zgodnie z Załącznikiem krajowym, z zestawami A2 + M2 + R3 [@ec7].

^ Współczynniki częściowe
| Wielkość | Współczynnik |
| --- | --- |
| $\tan\varphi$ i $c$ | 1,25 |
| $c_u$ | 1,4 |
| oddziaływania stałe | 1,0 |
| niekorzystne oddziaływania zmienne | 1,3 |
| opór | 1,0 |

Najniekorzystniejszą kombinację wybiera się metodą Bishopa, a następnie bada obiema metodami. Warunkiem jest $F_d \ge 1$ dla mniejszego wyniku.

## Dokładność {#accuracy limit slope validation}
^ Porównanie ze znanymi rozwiązaniami
| Zadanie | Różnica |
| --- | --- |
| nośność pasma według Prandtla | do 1,5 % |
| zbocza opublikowane przez Griffithsa i Lane'a | 1–5 % |
| suchy piasek, $F = \tan\varphi / \tan\beta$ | jak wyżej |

*Przykład.* Długie zbocze z suchego piasku o φ = 35° i nachyleniu 1:2 ma $F = 0,700/0,500 = 1,40$; przy współczynniku częściowym 1,25 daje to $F_d = 1,12$, a więc zbocze jest dostatecznie stateczne.
