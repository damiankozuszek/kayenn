=== algo-buckling | Wyboczenie i drgania – metoda | zagadnienie własne sztywność geometryczna mnożnik krytyczny alfa cr częstotliwość macierz mas lanczos algorytm
> Dwa zagadnienia własne na tej samej macierzy sztywności.

## Wyboczenie {#buckling algo buckling}
Siły z przypadku albo kombinacji dają sztywność geometryczną $\mathbf{K}_G$ – wpływ sił osiowych na zginanie. Mnożnik obciążenia, przy którym konstrukcja traci sztywność, wynika z równania

$$(\mathbf{K} + \alpha_{cr} \mathbf{K}_G) \mathbf{v} = \mathbf{0}$$

Najmniejsze mnożniki znajduje blokowa metoda Lanczosa. Udział biorą pręty, płyty i bryły, więc blachy mogą się wybaczać lokalnie. Siły pochodzą ze statyki liniowej, a w modelu nieliniowym ze stanu danej kombinacji, bez luźnych cięgien.

## Drgania {#modal algo modal}
$$(\mathbf{K} - \omega^2 \mathbf{M}) \mathbf{v} = \mathbf{0}, \quad f = \frac{\omega}{2\pi}$$

Macierz mas zawiera elementy oraz obciążenia działające w dół, podzielone przez g = 9,81 m/s² i pomnożone przez podane mnożniki. Tłumienia nie ma, a sztywność jest początkowa.

## Długości wyboczeniowe prętów {#lengths algo buckling steel timber}
Dla każdej kombinacji nośności wyznaczane są postacie wyboczenia całej konstrukcji. Pręt bierze udział w postaci, gdy jego własna siła wykonuje co najmniej 10 % pracy jego zginania (założenie twórcy programu). Wtedy

$$L_{cr} = \pi \sqrt{\frac{EI}{\alpha_{cr} N}}$$

Postać, w której końce pręta przesuwają się na boki, daje długość dowolnie dużą. W pozostałych długość jest ograniczona do odległości miejsc trzymających pręt. Wpisany współczynnik zastępuje to wszystko i mnoży tę odległość.

![Długość wyboczeniowa zależy od zamocowania i przesuwu końców](svg:lcr)

=== algo-fields | Ciepło i woda – metoda | równanie przewodnictwa konwekcja promieniowanie fourier darcy filtracja swobodne zwierciadło nieustalony algorytm
> Jedno równanie opisuje przepływ ciepła i wody; różnią się tylko wielkości.

## Ciepło {#heat algo heat temperature}
$$\rho c \frac{\partial T}{\partial t} = \nabla \cdot (\lambda \nabla T) + Q$$

Na powierzchni ciepło wymienia się według $q = h (T_a - T)$, a przy podanej emisyjności także przez promieniowanie, $q = \varepsilon \sigma (T_a^4 - T^4)$ w kelwinach. λ i c pochodzą z PN-EN ISO 10456 albo od Ciebie i nie zmieniają się z temperaturą. Płyty mają temperaturę po obu stronach, więc widać różnicę na grubości.

W czasie program używa niejawnej metody drugiego rzędu o dwóch etapach (SDIRK2), stabilnej dla każdego kroku.

![Temperatura w ścianie z płytą balkonu](heat)

## Woda w gruncie {#seep algo water}
Przepływ ustalony według prawa Darcy'ego:

$$\nabla \cdot (k \nabla h) = 0, \quad h = z + \frac{p}{\gamma_w}$$

gdzie γw = 10 kN/m³. Tam, gdzie ciśnienie jest ujemne, grunt leży nad wodą i jego wodoprzepuszczalność spada do jednej tysięcznej. Dzięki temu swobodne zwierciadło pojawia się samo na stałej siatce. Ściana, którą woda może wypływać, ma p = 0, dopóki woda wypływa, a poza tym jest zamknięta. Przepływu w czasie i strefy kapilarnej program nie śledzi.

![Poziom wody i swobodne zwierciadło w zaporze](seep)

## Działanie na konstrukcję {#action algo loads heat water}
Temperatura daje swobodne odkształcenia $\alpha \Delta T$; naprężenia powstają od tego, co trzyma konstrukcję. Ciśnienie wody działa jak siła w gruncie, a pokazywane naprężenia są efektywne: $\sigma' = \sigma + p$, rozciąganie dodatnie.

=== algo-slope | Zbocza – metoda | redukcja wytrzymałości bishop uproszczona okrąg poślizgu współczynnik stateczności woda ciśnienie porowe algorytm
> Dwie niezależne metody dla jednego współczynnika stateczności.

## Redukcja wytrzymałości {#srm algo slope}
Przekrój jest dzielony na trójkąty o sześciu węzłach, w płaskim stanie odkształcenia, z gruntem Mohra–Coulomba. Wytrzymałość dzieli się przez rosnące F (c/F, tan φ/F), aż równowaga przestanie istnieć; to F jest współczynnikiem stateczności. Kształtu osuwiska się nie zakłada – wychodzi jako pasmo uplastycznionego gruntu. Grunt o ψ < φ jest rozwiązywany tak, jak w [Uplastycznieniu gruntu](algo-nonlinear#mohr).

## Metoda Bishopa {#bishop algo slope}
Niezależnie program szuka najgorszego okręgu uproszczoną metodą Bishopa:

$$F = \frac{\sum [c b + (W - u b) \tan\varphi] / m_\alpha}{\sum W \sin\alpha}, \quad m_\alpha = \cos\alpha + \frac{\sin\alpha \tan\varphi}{F}$$

Sprawdza siatkę okręgów przechodzących przez dwa punkty powierzchni, a potem poprawia najgorszy. Różnica między metodami większa niż 10 % jest zgłaszana: zwykle prawdziwe osuwisko nie jest okręgiem albo jest cienkie, przy samej powierzchni.

![Okrąg poślizgu podzielony na paski](svg:bishop)

## Woda {#water algo slope water}
Pod zwierciadłem grunt ma ciężar w stanie nasyconym, a ciśnienie w porach to γw razy głębokość pod zwierciadłem. Woda stojąca nad terenem go dociska. Warstwy bez odpływu używają naprężeń całkowitych i cᵤ. Przepływ wody nie jest tu brany z analizy filtracji.

## Gwoździe, geosyntetyki i kotwy {#ties algo slope}
Siłę w danym miejscu ogranicza wytrzymałość i wyrywanie z obu końców; kotwa i gwóźdź z głowicą są trzymane przy powierzchni. Dla geosyntetyku opór na wyrywanie wynosi $2 k (\sigma'_v \tan\varphi + c)$ na metr, z k = 0,67, jeśli nie podano inaczej (założenie twórcy programu).

## Eurokod 7 {#ec7 algo slope}
Podejście obliczeniowe 3 z zestawami A2 + M2 + R3: tan φ i c dzielone przez 1,25, cᵤ przez 1,4, obciążenia zmienne mnożone przez 1,3. Najgorsza kombinacja GEO jest znajdowana metodą Bishopa, a potem sprawdzana obiema; mniejszy współczynnik musi wynosić co najmniej 1.
