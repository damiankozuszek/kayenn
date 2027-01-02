=== algo-nonlinear | Obliczenia nieliniowe – metoda | newton iteracja krok obciążenia uplastycznienie von mises mohr coulomb włókna warstwy nośność graniczna algorytm
> Rozdział opisuje wyznaczanie równowagi w modelach, których sztywność zależy od obciążenia: z materiałami uplastyczniającymi się, cięgnami i prętami o ograniczonej nośności.

## Zakres {#scope concept plastic limit analysis}
^ Źródła nieliniowości i stosowane metody
| Źródło | Metoda | Rozdział |
| --- | --- | --- |
| cięgna, pręty tylko ściskane, nośności prętów | od zdarzenia do zdarzenia, dokładna między zdarzeniami | [niżej](#events) |
| uplastycznienie metali | powrót na powierzchnię Hubera–Misesa | [niżej](#mises) |
| uplastycznienie gruntów | powrót na powierzchnię Coulomba–Mohra | [niżej](#mohr) |
| zarysowanie betonu | kolejne rysy i sztywność sieczna | [Zarysowanie](algo-cracking) |
| kontakt, poślizg | warstwa sprężysta o ograniczonym naprężeniu | [Kontakt i poślizg](algo-contact-bond) |
| zmiana geometrii | opis korotacyjny | [Duże przemieszczenia](algo-large) |

W takich modelach superpozycja nie obowiązuje. Każdą kombinację oblicza się osobno, od stanu nieobciążonego do pełnego obciążenia.

## Równowaga krok po kroku {#newton algo plastic limit}
Obciążenie rośnie proporcjonalnie do jednego mnożnika, $\mathbf{F} = \lambda \mathbf{F}_0$, od $\lambda = 0$ do $\lambda = 1$. Na każdym poziomie szuka się przemieszczeń, dla których znika wektor sił niezrównoważonych:
$$\mathbf{R}(\mathbf{u}) = \lambda \mathbf{F}_0 - \mathbf{F}_{int}(\mathbf{u}) = \mathbf{0}, \quad \mathbf{F}_{int} = \sum_e \int_{V_e} \mathbf{B}^T \mathbf{\sigma} dV$$ {residual}
Stosuje się metodę Newtona:

1. dla bieżących przemieszczeń $\mathbf{u}^i$ wyznacza się odkształcenia i naprężenia we wszystkich punktach całkowania, z historią odkształceń plastycznych z ostatniego przyjętego poziomu,
2. oblicza się wektor (@residual); jeżeli jego norma jest dostatecznie mała w porównaniu z obciążeniem, poziom zostaje przyjęty,
3. poprawkę wyznacza się z układu $\mathbf{K}_T \Delta \mathbf{u} = \mathbf{R}$, gdzie $\mathbf{K}_T = \partial \mathbf{F}_{int} / \partial \mathbf{u}$ jest sztywnością styczną zgodną ze sposobem całkowania naprężeń,
4. przyjmuje się $\mathbf{u}^{i+1} = \mathbf{u}^i + \Delta \mathbf{u}$ i wraca do kroku 1.

![Jeden krok obciążenia w metodzie Newtona](svg:newton)

W pobliżu rozwiązania błąd maleje kwadratowo. Jeżeli iteracja nie jest zbieżna, przyrost obciążenia zmniejsza się o połowę, a poziom powtarza od ostatniego przyjętego stanu.

Układ w kroku 3 rozwiązuje się iteracyjną metodą GMRES. Macierzą poprawiającą uwarunkowanie jest wcześniej rozłożona macierz symetryczna, rozkładana ponownie dopiero wtedy, gdy rośnie liczba iteracji. Jeden rozkład służy więc wielu poprawkom, a macierz styczna może być niesymetryczna, jak przy tarciu i w gruntach o $\psi \ne \varphi$.

## Cięgna i nośności prętów {#events algo large plastic bar}
Jeżeli ograniczenia mają tylko pręty (cięgna, pręty wyłącznie ściskane, nośności Nt, Nc, My, Mz), odpowiedź między dwoma zdarzeniami jest liniowa. Mnożnik, przy którym nastąpi kolejne zdarzenie, wyznacza się wprost:
$$\lambda_{k+1} = \lambda_k + \min_e \frac{N_{lim,e} - N_e(\lambda_k)}{dN_e / d\lambda}$$ {event}
^ Zdarzenia i ich skutki
| Zdarzenie | Skutek |
| --- | --- |
| cięgno traci naciąg | brak sztywności do chwili, gdy wydłużenie wróci do zera |
| pręt osiąga nośność, zniszczenie przez zerwanie | pręt jest usuwany, a jego siły przejmuje reszta konstrukcji |
| pręt osiąga Nt lub Nc, uplastycznienie | siła osiowa pozostaje stała; odciążenie jest sprężyste |
| moment zginający osiąga My lub Mz | przegub plastyczny na końcu elementu; nie odciąża się |

Po zerwaniu jednego pręta przy tym samym obciążeniu mogą ulec zniszczeniu kolejne; taki ciąg odpowiada katastrofie postępującej. Jeżeli konstrukcja staje się mechanizmem, osiągnięty mnożnik $\lambda$ jest jej nośnością wyrażoną jako wielokrotność zadanego obciążenia.

## Uplastycznienie stali i innych metali {#mises algo plastic}
Warunek Hubera–Misesa z liniowym wzmocnieniem izotropowym ma postać
$$\sigma_{eq} = \sqrt{\frac{3}{2} \mathbf{s} : \mathbf{s}} \le f_y + H \bar{\varepsilon}_p$$ {vm}
gdzie $\mathbf{s}$ jest dewiatorem naprężenia, $H$ modułem wzmocnienia, a $\bar{\varepsilon}_p$ zastępczym odkształceniem plastycznym. Naprężenia całkuje się niejawnie metodą powrotu na powierzchnię plastyczności [@souza]. Najpierw wyznacza się naprężenie próbne, jak dla przyrostu sprężystego. Jeżeli nie spełnia ono (@vm), zostaje sprowadzone na powierzchnię wzdłuż normalnej:
$$\Delta \gamma = \frac{\sigma_{eq}^{tr} - f_y - H \bar{\varepsilon}_p}{3G + H}, \quad \mathbf{s} = \left(1 - \frac{3 G \Delta \gamma}{\sigma_{eq}^{tr}}\right) \mathbf{s}^{tr}$$ {return}
Ciśnienie się nie zmienia, ponieważ metale uplastyczniają się bez zmiany objętości.

^ Całkowanie naprężeń w elementach
| Element | Co jest śledzone |
| --- | --- |
| pręt | 5 przekrojów na długości każdego elementu (Gauss–Lobatto), podzielonych na włókna; N działa razem z oboma momentami, ścinanie i skręcanie pozostają sprężyste |
| płyta | 8 warstw na grubości w płaskim stanie naprężenia; ścinanie poprzeczne pozostaje sprężyste |
| bryła | 4 punkty w każdym czworościanie |

![Zależność naprężenie–odkształcenie i warstwy płyty](svg:mises)

Pręty mają sformułowanie naprężeniowe [@spacone]: siły na długości elementu spełniają równowagę dokładnie, dlatego strefę plastyczną przy końcu pręta opisuje się bez dzielenia go na krótkie elementy.

*Sprawdzenia.* Przekrój prostokątny osiąga moment plastyczny $W_{pl} f_y = 1,5 W_{el} f_y$. Obciążenie graniczne belki obustronnie utwierdzonej, obciążonej równomiernie, wynosi $16 M_{pl} / L^2$; program odtwarza je z dokładnością 0,3 %.

## Uplastycznienie gruntu {#mohr algo plastic slope solid}
Warunek Coulomba–Mohra ogranicza naprężenie styczne na każdej płaszczyźnie przez spójność $c$ i kąt tarcia $\varphi$:
$$\tau \le c + \sigma_n \tan\varphi$$ {mc}
W naprężeniach głównych, przy rozciąganiu dodatnim i $\sigma_1 \ge \sigma_2 \ge \sigma_3$, przyjmuje on postać
$$f = (\sigma_1 - \sigma_3) + (\sigma_1 + \sigma_3) \sin\varphi - 2 c \cos\varphi \le 0$$ {mcp}
Powierzchnia jest ostrosłupem o sześciu ścianach. Naprężenie próbne sprowadza się na ścianę, krawędź lub wierzchołek, zależnie od jego położenia [@souza]. Kierunek odkształceń plastycznych określa kąt dylatancji $\psi$.

![Granica wytrzymałości gruntu i koła naprężeń](svg:mohr)

Przy $\psi < \varphi$ zagadnienie jest niestowarzyszone i bezpośrednia iteracja często zawodzi. Stosuje się wtedy metodę [@krabb]: rozwiązuje się ciąg zagadnień stowarzyszonych z kątem $\psi$, w których spójność $c^*$ dobiera się w każdym punkcie tak, aby wytrzymałość była równa rzeczywistej przy bieżącym naprężeniu średnim $p = -(\sigma_1 + \sigma_3)/2$:
$$c^* \cos\psi = c \cos\varphi + p (\sin\varphi - \sin\psi)$$ {krabb}
Ciąg kończy się, gdy $c^*$ przestaje się zmieniać. Grunt bez odpływu wody opisuje się, przyjmując $\varphi = 0$ i $c = c_u$ w naprężeniach całkowitych.

> Najtrudniejszym przypadkiem jest grunt o φ około 30° i ψ = 0. Obliczenia mogą zakończyć się przed rzeczywistą granicą, a wyznaczona nośność być zaniżona – dla ławy o 15 % względem rozwiązania Prandtla.

## Obciążenie przy zniszczeniu {#limit algo limit}
Po osiągnięciu pełnego obciążenia obliczenia można kontynuować na dwa sposoby. Albo zwiększa się dalej obciążenie, $\lambda > 1$, albo pozostawia je bez zmian i redukuje wytrzymałość:
$$c_F = \frac{c}{F}, \quad \tan\varphi_F = \frac{\tan\varphi}{F}, \quad f_{y,F} = \frac{f_y}{F}$$ {reduction}
aż równowaga przestanie istnieć. Wynikiem jest ostatni poziom, na którym ją znaleziono. Zniszczenie rozpoznaje się po przemieszczeniach rosnących bez ograniczeń; obraz tego wzrostu pokazuje mechanizm zniszczenia. Jeżeli obliczenia kończą się bez takiego wzrostu, program ostrzega, że wyznaczona granica jest niepewna.

Pierwszy sposób jest właściwy dla konstrukcji obciążonych z zewnątrz, drugi – dla zboczy i wykopów, w których obciążeniem jest ciężar samego gruntu.

=== algo-cracking | Zarysowanie betonu – metoda | rysa wytrzymałość na rozciąganie fctm szerokość rysy kolejne rysy algorytm
> Rozdział opisuje powstawanie rys w płytach i bryłach betonowych. Rysy wprowadza się kolejno, a każda z nich odciąża beton w swoim sąsiedztwie.

## Model materiału {#criterion algo crack}
Beton jest liniowo sprężysty do chwili zarysowania. Element pęka, gdy największe główne naprężenie rozciągające w jego środku ciężkości osiąga wytrzymałość na rozciąganie:
$$\sigma_1 \ge f_{ct}$$ {crack}
gdzie $f_{ct}$ jest wartością podaną przez użytkownika albo domyślnie średnią wytrzymałością $f_{ctm}$ klasy betonu (Tablica 3.1 normy [@ec2]; 2,9 MPa dla C30/37). Rysa jest prostopadła do kierunku $\sigma_1$, a jej kierunek później się nie zmienia (model rys ustalonych).

^ Sztywność elementu zarysowanego
| Kierunek | Rysa otwarta | Rysa zamknięta |
| --- | --- | --- |
| w poprzek rysy | $10^{-5} E$ | $E$ |
| wzdłuż rysy | $E$ | $E$ |
| ścinanie wzdłuż rysy | 0,1 sztywności początkowej | 0,1 sztywności początkowej |

Czworościan może mieć do trzech rys, a płyta – dwie. W płytach warunek dotyczy stanu membranowego, czyli ścian i tarcz. Beton ściskany pozostaje sprężysty i nie ulega zmiażdżeniu.

## Kolejność rys {#order algo crack}
Gdyby wszystkie elementy o przekroczonej wytrzymałości pękały jednocześnie, zamiast rys powstałaby szeroka strefa równomiernie osłabionego betonu. Obliczenia prowadzi się więc od rysy do rysy:

1. dla bieżącej sztywności wyznacza się poziom obciążenia, przy którym najbardziej wytężony element bez rysy osiąga wytrzymałość, $\lambda = \lambda_k f_{ct} / \max \sigma_1$,
2. elementy osiągające wytrzymałość porządkuje się według ilorazu $\sigma_1 / f_{ct}$; każdy przyjęty wstrzymuje kandydatów leżących wzdłuż normalnej do jego rysy bliżej niż dwa rozmiary siatki,
3. w przyjętych elementach zmienia się sztywność i rozwiązuje model ponownie na tym samym poziomie; beton obok nowej rysy zostaje odciążony,
4. kroki 2 i 3 powtarza się, dopóki pękają kolejne elementy, po czym wraca się do kroku 1.

![Numery pokazują kolejność rys w zginanej belce](svg:crack-order)

Elementy leżące w płaszczyźnie rysy nie są wstrzymywane, dlatego rysa rozwija się jako linia. Rysa, która w obrębie jednego poziomu kilkakrotnie otwiera się i zamyka, pozostaje otwarta.

Zbrojenie modeluje się prętami. Przy pełnej przyczepności mają one wspólne węzły z betonem, a przy [poślizgu](algo-contact-bond#bond) łączą się z nim sprężynami.

## Szerokość rysy {#width algo crack}
Szerokość pokazana na mapie jest iloczynem odkształcenia w poprzek rysy i wymiaru elementu w tym kierunku:
$$w = \varepsilon_n h_e$$ {width}
Definicja ta jest założeniem twórcy programu. Nie jest to szerokość obliczeniowa $w_k$ według PN-EN 1992-1-1, wyznaczana w [wymiarowaniu płyt i ścian](algo-rc#cracks). Linie rys prowadzi się po powierzchni przez miejsca, w których szerokość ma lokalne maksimum; ich grubość na rysunku jest proporcjonalna do szerokości i powiększona.

## Ograniczenia {#limits limit crack}
- Model jest kruchy: po zarysowaniu rozciąganie nie jest przenoszone (brak osłabienia stopniowego). Wynik zależy więc w pewnym stopniu od siatki. Elementy powinny być małe w porównaniu z rozstawem rys.
- Beton bez zbrojenia niszczy się przy pierwszej rysie; obliczenia kończą się mechanizmem.
- Zarysowania nie można łączyć z uplastycznieniem, kontaktem, temperaturą ani etapami budowy.
- Wiarygodnym wynikiem jest siła w zbrojeniu rozciąganym; warto ją porównać z obliczeniem ręcznym, $F_s \approx M/z$.

=== algo-contact-bond | Kontakt i poślizg – metoda | kontakt tarcie coulomb poślizg przyczepność model code 2010 pal pobocznica algorytm
> Rozdział opisuje połączenia przenoszące ograniczone naprężenia: kontakt powierzchni z tarciem oraz przyczepność prętów osadzonych w betonie lub gruncie.

## Kontakt powierzchni {#contact algo contact}
Siatka jest rozdzielona wzdłuż powierzchni styku, tak że każda strona ma własne węzły. Między nimi leży cienka warstwa sprężysta bez wytrzymałości na rozciąganie:
$$p = k_n \langle \delta - g \rangle, \quad k_n = 100 \frac{E}{h}, \quad |\tau| \le \mu p$$ {contact}
gdzie $\delta$ oznacza zbliżenie powierzchni, $g$ początkową szczelinę, $E$ moduł części podatniejszej, a $h$ rozmiar jej elementów; nawias oznacza zero dla wartości ujemnych. Sztywność wzdłuż powierzchni jest połową $k_n$. Warstwa jest na tyle sztywna, że nie wpływa widocznie na wyniki; jej odkształcenie stanowi około jednej setnej odkształcenia jednej warstwy elementów.

Naprężenia całkuje się w sześciu punktach każdego trójkąta powierzchni. Tarcie nie spełnia stowarzyszonego prawa płynięcia, gdyż przesuw nie powoduje unoszenia. Równowagi szuka się więc przy ustalonych granicach naprężenia stycznego, po czym aktualizuje się je zgodnie z dociskiem, aż obie wielkości będą zgodne.

![Docisk tylko na styku; przesuw po przekroczeniu μp](svg:contact)

Spójność styku nie jest dostępna, a wzajemne przemieszczenie przyjmuje się jako małe: punkt zachowuje swój odpowiednik po drugiej stronie. Sztywność warstwy i proponowane $\mu = 0,3$ są założeniami twórcy programu.

*Sprawdzenie.* Blok dociśnięty siłą $N$ pozostaje w spoczynku pod siłą poziomą 0,98·μN, a przesuwa się przy 1,02·μN.

## Poślizg prętów żebrowanych w betonie {#bond algo bond}
Pręt ma własne węzły połączone z bryłą sprężynami rozłożonymi na jego powierzchni. Naprężenie przyczepności zależy od poślizgu $s$ według fib Model Code 2010 [@mc2010, Tablica 6.1-1], dla zniszczenia przez wyciąganie i wartości średnich:
$$\tau = \tau_{max} (s/s_1)^{0,4}$$ {bond}
dla $s \le s_1$; następnie $\tau = \tau_{max}$ do $s_2$ i liniowy spadek do $0,4 \tau_{max}$ przy $s_3$.

^ Parametry przyczepności prętów żebrowanych
| Parametr | Dobre warunki przyczepności | Pozostałe warunki |
| --- | --- | --- |
| $\tau_{max}$ [MPa] | $2,5 \sqrt{f_{cm}}$ | $1,25 \sqrt{f_{cm}}$ |
| $s_1$ [mm] | 1,0 | 1,8 |
| $s_2$ [mm] | 2,0 | 3,6 |
| $s_3$ [mm] | max(0,6·d; $s_2$ + 2) | max(0,6·d; $s_2$ + 2) |

W Model Code $s_3$ jest rozstawem żeber w świetle; wartość z tablicy zastępuje go i jest założeniem twórcy programu. Dobre warunki mają pręty pionowe oraz poziome w dolnej części elementu (jak w PN-EN 1992-1-1, 8.4.2).

![Naprężenie przyczepności w zależności od poślizgu](svg:bond)

*Przykład.* Dla betonu C30/37, $f_{cm}$ = 38 MPa, wytrzymałość wynosi $\tau_{max} = 2,5 \sqrt{38} = 15,4$ MPa w warunkach dobrych i 7,7 MPa w pozostałych.

Rozłupania otuliny nie sprawdza się. W poprzek osi pręt jest połączony sprężynami dziesięciokrotnie sztywniejszymi.

## Pręty w gruncie {#soil algo bond slope}
Graniczne naprężenie na pobocznicy pala, gwoździa lub kotwy rośnie z dociskiem gruntu do pręta:
$$\tau \le k (c + \sigma'_n \tan\varphi), \quad k = 2/3$$ {skin}
Wartość $k$ można zmienić. Docisk $\sigma'_n$ jest średnim naprężeniem normalnym w poprzek pręta w sąsiednich elementach i aktualizuje się w trakcie obliczeń. Sztywność sprężysta wzdłuż pobocznicy wynosi $10 G/d$, gdzie $G$ jest modułem ścinania gruntu, a $d$ średnicą. Pod podstawą pala można uwzględnić opór działający wyłącznie przy ściskaniu, o sztywności $30 G/d$. Sztywności te są założeniami twórcy programu. Zmian w gruncie spowodowanych wykonaniem pala nie uwzględnia się.

## Inne pary materiałów {#own algo bond}
Dla dowolnych dwóch materiałów granicę można podać wprost, jako sumę części stałej i części proporcjonalnej do docisku:
$$\tau \le \tau_0 + \mu \sigma_n$$ {own}
Program wymienia pary materiałów znalezione na długości pręta. Jeżeli pręt przechodzi przez kilka brył, każda para ma własne prawo.

## Siły wzdłuż pręta {#forces algo bond bar results}
Naprężenie na powierzchni stanowi ciągłe obciążenie pręta, a siła osiowa wynika z równowagi, tak jak w [prętach połączonych z płytami](algo-forces#tied). Ciężar pręta wewnątrz bryły przyjmuje się jako różnicę między jego ciężarem własnym a ciężarem zastąpionego materiału; w przeciwnym razie objętość pręta byłaby liczona dwukrotnie.

=== algo-large | Duże przemieszczenia – metoda | nieliniowość geometryczna korotacyjna green drugi rząd p-delta przeskok algorytm
> Rozdział opisuje obliczenia, w których równowagę zapisuje się na konstrukcji odkształconej.

## Opis ruchu {#method algo large}
Pręty i płyty opisuje się metodą korotacyjną [@felippa]. Z każdym elementem porusza się i obraca układ lokalny. Przemieszczenia węzłów dzieli się na ruch tego układu, który może być dowolnie duży, oraz odkształcenie mierzone w układzie, które jest małe:
$$\mathbf{F}_{int} = \sum_e \mathbf{T}_e^T(\mathbf{u}) \mathbf{f}_e(\mathbf{d}_e(\mathbf{u}))$$ {corot}
Siły $\mathbf{f}_e$ w układzie lokalnym wyznacza się z tych samych zależności co w analizie liniowej, także z uplastycznieniem. Obroty węzłów opisują wektory obrotu, których składanie jest ścisłe.

![Układ, który porusza się z elementem](svg:corot)

Bryły opisuje się odkształceniem Greena i drugim naprężeniem Pioli–Kirchhoffa:
$$\mathbf{E} = \frac{1}{2} (\mathbf{F}^T \mathbf{F} - \mathbf{I})$$ {green}
gdzie $\mathbf{F}$ jest gradientem deformacji. Obciążenia zachowują wartość i kierunek w przestrzeni; nie obracają się razem z konstrukcją.

## Efekty drugiego rzędu {#pdelta concept large buckling}
Sztywność styczna zawiera wpływ bieżących sił:
$$\mathbf{K}_T = \mathbf{K}_0 + \mathbf{K}_G$$ {kt}
Rozciąganie zwiększa sztywność, a ściskanie ją zmniejsza. Uwzględnia się w ten sposób oba efekty drugiego rzędu: od przemieszczeń węzłów (P–Δ) i od ugięcia pręta między węzłami (P–δ). Do tak otrzymanych sił nie należy stosować dodatkowych współczynników zwiększających.

*Przykład.* Moment w utwierdzeniu słupa wspornikowego z siłą poziomą na wierzchołku wzrasta w przybliżeniu $1/(1 - N/N_{cr})$ razy. Przy $N/N_{cr}$ = 0,2 wzrost wynosi 25 %. Porównanie tej wartości z wynikiem programu jest wygodnym sprawdzeniem ustawień.

## Utrata stateczności {#stability algo large buckling}
Równowaga jest stateczna, gdy macierz $\mathbf{K}_T$ jest dodatnio określona. Sprawdza się to na każdym poziomie podczas rozkładu macierzy. Gdy konstrukcja traci stateczność – ulega wyboczeniu lub przeskakuje do innej postaci – obliczenia zostają zakończone, a program podaje ostatni poziom stateczny. Ścieżki za tym punktem nie śledzi się.

Imperfekcji program nie dodaje. Idealnie prosty słup przenosi pełną siłę Eulera. Wstępne wygięcie lub niewielką siłę poprzeczną trzeba wprowadzić do modelu; wartości podaje PN-EN 1993-1-1, 5.3.

## Zwisające cięgna {#cables algo large}
Cięgno przenosi wyłącznie siłę osiową. Pojedyncze proste cięgno obciążone poprzecznie znajduje swój zwis w każdej analizie, także liniowej, ponieważ na osi nieodkształconej równowaga byłaby niemożliwa. Dla cięgna o rozpiętości $L$ pod obciążeniem $q$ zwis $f$ i siłę poziomą $H$ wiąże zależność $H = q L^2 / (8 f)$.

=== algo-stages | Etapy budowy – metoda | etap budowy aktywacja odkształcenie początkowe naciąg algorytm
> Rozdział opisuje obliczenia konstrukcji, której elementy, podpory i obciążenia pojawiają się i znikają w trakcie budowy.

## Jak rozwiązywany jest etap {#method algo stages}
Wszystkie etapy korzystają z jednej siatki. Elementy nieobecne nie mają sztywności ani ciężaru. W etapie $n$ obciążenie zmienia się od sił wewnętrznych pozostawionych przez poprzedni etap w elementach nadal obecnych do pełnych obciążeń etapu bieżącego:
$$\mathbf{F}(\lambda) = \mathbf{F}_{0} + \lambda (\mathbf{F}_{n} - \mathbf{F}_{0}), \quad 0 \le \lambda \le 1$$ {stage}
gdzie $\mathbf{F}_0$ oznacza siły pozostawione, a $\mathbf{F}_n$ obciążenia etapu. Po usunięciu elementu siła, którą przenosił, przestaje być zrównoważona; różnica w (@stage) przekazuje ją na resztę konstrukcji. Wszystkie zmiany jednego etapu zachodzą razem, proporcjonalnie do $\lambda$. Jeżeli ich kolejność jest istotna, należy je rozdzielić na dwa etapy.

## Narodziny elementu {#birth algo stages}
Element mierzy swoje odkształcenia od przemieszczeń $\mathbf{u}_0$ istniejących w chwili jego pojawienia się:
$$\mathbf{\varepsilon} = \mathbf{B} (\mathbf{u} - \mathbf{u}_0)$$ {birth}
zaczyna więc bez naprężeń. Nowe pręty i płyty przedłużają odkształconą część stycznie do niej. Nowe bryły, na przykład warstwy nasypu, oraz nowe podpory zaczynają w położeniu podanym w modelu; podpora utrzymuje miejsce, w którym zastaje konstrukcję.

![Nowy odcinek przedłuża ugiętą część](svg:stages)

*Przykład.* Belka obciążona ciężarem własnym $g$ zostaje podparta w środku rozpiętości po ugięciu. Podpora nie przejmuje siły od $g$; dopiero obciążenie dodane później rozkłada się na trzy podpory. Gdyby wszystkie podpory istniały od początku, środkowa przenosiłaby $1,25 g L_1$, gdzie $L_1$ jest połową rozpiętości.

## Naciąg cięgien i prętów {#pull algo stages}
W etapie naciągu siła w pręcie jest zadana, a pręt nie wnosi własnej sztywności. Na końcu etapu ustala się jego długość w stanie beznaprężeniowym. W następnych etapach siła zmienia się razem z konstrukcją, dlatego naciąg każdego kolejnego cięgna zmienia siły w poprzednich, tak jak na budowie. O wymiarowaniu decydują siły po ostatnim etapie, a nie te zadane przy naciągu.

## Uplastycznienie, kontakt i poślizg {#nonlinear algo stages plastic contact bond}
Odkształcenia plastyczne, poślizgi i rozwarcia są zachowywane przez wszystkie etapy. {Nośność graniczna} może być wyznaczona po każdym etapie; stan zostaje potem przywrócony, a następny etap przebiega tak, jakby nośności nie badano.

## Ograniczenia {#limits limit stages}
Czas nie występuje w obliczeniach: pełzania, skurczu, przyrostu wytrzymałości betonu i konsolidacji gruntu nie uwzględnia się. Wyników etapów nie łączy się w kombinacje; jeżeli potrzebne są wartości obliczeniowe, współczynniki częściowe trzeba wprowadzić do obciążeń etapów.
