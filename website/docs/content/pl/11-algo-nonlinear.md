=== algo-nonlinear | Obliczenia nieliniowe – metoda | newton iteracja krok obciążenia uplastycznienie von mises mohr coulomb włókna warstwy nośność graniczna algorytm
> Jak program znajduje równowagę, gdy sztywność zależy od obciążenia.

## Równowaga krok po kroku {#newton algo plastic limit}
Obciążenie rośnie od zera do pełnego, $\mathbf{F} = \lambda \mathbf{F}_0$. Na każdym poziomie program szuka przemieszczeń, dla których siły wewnętrzne równoważą obciążenie:

$$\mathbf{R}(\mathbf{u}) = \lambda \mathbf{F}_0 - \mathbf{F}_{int}(\mathbf{u}) = \mathbf{0}$$

metodą Newtona: pozostała siła jest rozwiązywana z bieżącą (styczną) sztywnością, i tak do skutku, aż zniknie. Gdy krok nie jest zbieżny, zostaje zmniejszony o połowę. Każda kombinacja jest rozwiązywana osobno; historia uplastycznienia i poślizgu przechodzi z kroku na krok.

![Jeden krok obciążenia w metodzie Newtona](svg:newton)

## Cięgna i nośności prętów {#events algo large plastic bar}
Model, w którym ograniczenia mają tylko pręty (cięgna, pręty tylko ściskane, nośności Nt, Nc, My, Mz), jest rozwiązywany **od zdarzenia do zdarzenia**. Między zdarzeniami jest liniowy, więc obciążenie, przy którym następny pręt się luzuje, napina, uplastycznia albo zrywa, jest znajdowane dokładnie. Zerwany pręt znika, a jego siła przechodzi na resztę. Przeguby plastyczne z tej metody się nie odciążają.

## Uplastycznienie stali i innych metali {#mises algo plastic}
Warunek von Misesa z liniowym wzmocnieniem:

$$\sigma_{eq} = \sqrt{\frac{3}{2} \mathbf{s} : \mathbf{s}} \le f_y + H \bar{\varepsilon}_p$$

| Element | Co jest śledzone |
| --- | --- |
| pręt | 5 przekrojów na długości każdego elementu, podzielonych na włókna; N działa razem z oboma momentami, ścinanie i skręcanie zostają sprężyste |
| płyta | 8 warstw na grubości w płaskim stanie naprężenia; ścinanie poprzeczne zostaje sprężyste |
| bryła | 4 punkty w każdym czworościanie |

![Zależność naprężenie–odkształcenie i warstwy płyty](svg:mises)

## Uplastycznienie gruntu {#mohr algo plastic slope solid}
Warunek Mohra–Coulomba ze spójnością c, tarciem φ i dylatancją ψ:

$$\tau \le c + \sigma_n \tan\varphi$$

Naprężenie wraca na powierzchnię warunku w naprężeniach głównych. Przy ψ < φ program rozwiązuje ciąg zadań z ψ = φ, w których spójność jest dopasowana do bieżącego nacisku (Krabbenhøft 2012), bo bezpośrednia droga często nie jest zbieżna. Grunt bez odpływu wody używa φ = 0 i cᵤ.

Najtrudniejszy jest grunt o φ około 30° i ψ = 0: program może się zatrzymać przed prawdziwą granicą, więc znaleziona nośność bywa za mała – w teście ławy fundamentowej o 15 %.

![Granica wytrzymałości gruntu i koła naprężeń](svg:mohr)

## Obciążenie przy zniszczeniu {#limit algo limit}
Po osiągnięciu pełnego obciążenia albo mnoży się je przez λ, albo dzieli wytrzymałość przez F:

$$c_F = \frac{c}{F}, \quad \tan\varphi_F = \frac{\tan\varphi}{F}$$

aż równowaga przestanie istnieć, a przemieszczenia zaczną rosnąć bez ograniczeń. Wynikiem jest ostatni poziom z równowagą. Gdy obliczenia zatrzymają się bez takiego wzrostu, program ostrzega, że granica jest wątpliwa.

=== algo-cracking | Zarysowanie betonu – metoda | rysa wytrzymałość na rozciąganie fctm szerokość rysy kolejne rysy algorytm
> Rysy pojawiają się jedna po drugiej, a każda odciąża beton obok siebie.

## Kiedy element pęka {#criterion algo crack}
Element pęka, gdy największe rozciąganie w jego środku osiąga $f_{ct}$ – Twoją wartość albo fctm klasy. Rysa staje prostopadle do tego rozciągania. W poprzek traci sztywność (do 10⁻⁵ E), zachowuje jedną dziesiątą sztywności na ścinanie, a po zamknięciu odzyskuje pełną. Czworościan może mieć do trzech rys, płyta dwie. Beton ściskany pozostaje sprężysty i się nie miażdży.

## Kolejność rys {#order algo crack}
Obciążenie idzie od rysy do rysy: następny poziom to ten, przy którym najbardziej wytężony niezarysowany element osiąga wytrzymałość. Naraz pękają tylko niektóre – nowa rysa wstrzymuje elementy obok siebie wzdłuż swojej normalnej, bliższe niż dwa rozmiary siatki – i model jest rozwiązywany jeszcze raz. Dlatego rysy wychodzą jako osobne linie, jak w rzeczywistości, a nie jako spękany obszar.

![Numery pokazują kolejność rys w zginanej belce](svg:crack-order)

## Szerokość rysy {#width algo crack}
Szerokość na mapie to odkształcenie w poprzek rysy pomnożone przez rozmiar elementu. To założenie twórcy programu. Nie jest to obliczeniowa szerokość wk z PN-EN 1992-1-1; tę wyznacza wymiarowanie płyt i ścian.

## Czego się spodziewać {#limits limit crack}
Rysa jest krucha, bez osłabienia, więc wynik trochę zależy od siatki. Użyj elementów małych w stosunku do rozstawu rys i porównaj sumę sił w prętach z obliczeniem ręcznym.

=== algo-contact-bond | Kontakt i poślizg – metoda | kontakt tarcie coulomb poślizg przyczepność model code 2010 pal pobocznica algorytm
> Jak części dociskają się, przesuwają i odrywają oraz jak pręt ślizga się w betonie i gruncie.

## Kontakt powierzchni {#contact algo contact}
Siatka jest rozcinana wzdłuż powierzchni, więc każda strona ma własne węzły. Między nimi leży cienka sprężysta warstwa, która przenosi tylko docisk:

$$p = k_n \delta, \quad k_n = 100 \frac{E}{h}, \quad |\tau| \le \mu p$$

gdzie E należy do bardziej podatnej części, a h to rozmiar jej elementów. Warstwa jest na tyle sztywna, że nie zmienia widocznie wyników. Najpierw zamyka się luz. Spójności nie ma, a przesuw jest mały: punkt zachowuje swojego partnera po drugiej stronie. Sztywność warstwy i proponowane μ = 0,3 to założenia twórcy programu.

![Docisk tylko na styku; przesuw po przekroczeniu μp](svg:contact)

## Poślizg prętów żebrowanych w betonie {#bond algo bond}
Pręt dostaje własne węzły, połączone z bryłą sprężynami na pobocznicy. Naprężenie zależy od poślizgu według fib Model Code 2010, Tablica 6.1-1, wyciąganie, wartości średnie:

$$\tau = \tau_{max} (s/s_1)^{0,4}$$

do s₁, dalej stałe, a potem malejące do wartości resztkowej. Rozłupania otuliny program nie sprawdza.

![Naprężenie przyczepności w zależności od poślizgu](svg:bond)

## Pręty w gruncie {#soil algo bond slope}
Granica na pobocznicy rośnie z naciskiem na pręt:

$$\tau \le k (c + \sigma'_n \tan\varphi)$$

na początku z k = 2/3. Dla pala można dodać opór pod podstawą, działający tylko przy ściskaniu. Zmiany gruntu wywołane wykonaniem pala nie są uwzględnione.

## Inne pary materiałów {#own algo bond}
Dla dowolnych dwóch materiałów granicę podajesz sam: część stałą τ i część μ mnożoną przez nacisk. Program nazywa pary materiałów, które znalazł wzdłuż pręta, i dla każdej stosuje jej zależność.

## Siły wzdłuż pręta {#forces algo bond bar results}
Naprężenie na pobocznicy jest ciągłym obciążeniem wzdłuż pręta, a siła osiowa wynika z równowagi pod tym obciążeniem. Pręt wewnątrz bryły waży tylko tyle, o ile jest cięższy od materiału, którego miejsce zajmuje.

=== algo-large | Duże przemieszczenia – metoda | nieliniowość geometryczna korotacyjna green drugi rząd p-delta przeskok algorytm
> Równowaga jest zapisana na odkształconej konstrukcji.

## Opis {#method algo large}
Każdy pręt i każda płyta ma własny układ, który przesuwa się i obraca razem z elementem; w tym układzie odkształcenia są małe (metoda korotacyjna). Bryły używają odkształceń Greena i drugich naprężeń Pioli–Kirchhoffa. Obroty mogą być duże. Obciążenia zachowują kierunki w przestrzeni.

Sztywność styczna zawiera wpływ bieżących sił, $\mathbf{K}_T = \mathbf{K}_0 + \mathbf{K}_G$, więc rozciąganie usztywnia konstrukcję, a ściskanie ją osłabia. Obejmuje to w całości efekty drugiego rzędu (P–Δ i P–δ).

![Układ, który porusza się z elementem](svg:corot)

## Utrata stateczności {#stability algo large buckling}
Gdy sztywność styczna przestaje być dodatnia, równowaga jest niestateczna: konstrukcja wybacza się albo przeskakuje. Program zatrzymuje się tam i podaje osiągnięte obciążenie. Dalszej ścieżki nie śledzi.

Imperfekcje nie są dodawane. Idealnie prosty słup przenosi pełną siłę Eulera, więc nadaj mu małe wygięcie albo siłę poprzeczną.

## Zwisające cięgna {#cables algo large}
Cięgno przenosi tylko siłę osiową. Pojedyncze proste cięgno obciążone w poprzek samo znajduje swój zwis, bo bez niego nie byłoby równowagi.

=== algo-stages | Etapy budowy – metoda | etap budowy aktywacja odkształcenie początkowe naciąg algorytm
> Jeden model, w którym każdy element zaczyna się odkształcać w chwili wbudowania.

## Jak rozwiązywany jest etap {#method algo stages}
Wszystkie etapy mają wspólną siatkę. Nieobecne elementy nie mają sztywności. W etapie obciążenie przechodzi od sił pozostałych z poprzedniego do pełnych obciążeń bieżącego:

$$\mathbf{F}(\lambda) = \mathbf{F}_{left} + \lambda (\mathbf{F}_{stage} - \mathbf{F}_{left})$$

Wszystko, co zmienia się w jednym etapie, zmienia się razem, proporcjonalnie do λ. Gdy element znika, siła, którą przenosił, jest oddawana reszcie.

## Narodziny elementu {#birth algo stages}
Element mierzy odkształcenia od przemieszczeń z chwili, w której się pojawił, więc zaczyna bez naprężeń. Nowe pręty i płyty są przedłużeniem odkształconej części, stycznie do niej. Nowe bryły zaczynają w miejscu podanym w modelu.

![Nowy odcinek przedłuża ugiętą część](svg:stages)

## Naciąg cięgien i prętów {#pull algo stages}
W etapie naciągania siła jest zadana, a pręt nie ma własnej sztywności. Potem jego długość zostaje ustalona i siła zmienia się razem z konstrukcją, więc następne naciągane cięgno zmienia wcześniejsze, tak jak na budowie.

## Uplastycznienie, kontakt i poślizg {#nonlinear algo stages plastic contact bond}
Zachowują swoją historię przez wszystkie etapy. {Nośność graniczna} może być wyznaczona po każdym etapie.
