=== code-loads | Obciążenia normowe | śnieg wiatr użytkowe formularz okno eurokod norma
> Moduł wyznacza charakterystyczne obciążenia śniegiem, wiatrem i użytkowe na podstawie danych wymaganych przez normy, bez dowolnego wpisywania współczynników normowych.

Należy otworzyć {Obciążenia → Obciążenia normowe}. Należy wypełnić formularz; wyniki, wzory i model 3D przeliczają się w trakcie pisania. {Model 3D} otwiera model w osobnym oknie, {Dodaj do projektu} dodaje przypadek do projektu.

![Formularz obciążenia śniegiem z wynikami](codes-snow)

## Wartości, których nie można wpisać {#strict concept snow wind imposed codes}
Okno przyjmuje tylko to, co norma pozostawia do wyboru. Na przykład bazowe ciśnienie prędkości wiatru wynika ze strefy i wysokości, a ciśnienie wewnętrzne tylko z metod normy. Dlatego przy poprawnie podanych danych wynik jest zgodny z normą. Dowolne wartości wpisuje się w [obciążeniach własnych](own-loads).

## Postać wyników {#results concept snow wind imposed}
Każda wartość jest charakterystyczna, z krokami pośrednimi i punktami normy. Raport przypadku można przeczytać na karcie, na wydruku albo jako tekst poleceniem `RESULTS`.

## Dodanie obciążenia do projektu {#add howto snow wind imposed}
Najpierw należy ustawić lokalizację projektu, aby strefy były właściwe. Należy wypełnić formularz, kliknąć {Dodaj do projektu} i przejść do następnego przypadku: okno zostaje otwarte z wprowadzonymi danymi. Aby zmienić przypadek później, należy użyć {Edytuj} na jego karcie.

## Zakres norm {#scope ref codes snow wind imposed}
^ Uwzględnione części norm
| Norma | Zakres |
| --- | --- |
| PN-EN 1991-1-1 | kategorie użytkowania A–I, składowanie, pojazdy i wózki widłowe, ścianki działowe, współczynniki redukcyjne, bariery (Załącznik B) |
| PN-EN 1991-1-3 | rozdziały 4–6, Załącznik B w zakresie Załącznika krajowego, Załącznik D |
| PN-EN 1991-1-4 | rozdziały 4–7, Załączniki A (orografia, sąsiedztwo, wysokość przemieszczenia), B (współczynnik konstrukcyjny), F (tłumienie) |

Uwzględnia się załączniki krajowe oraz zmiany i poprawki opublikowane przez PKN. Zagadnienia spoza tego zakresu wymienia strona [Czego program nie obejmuje](limits#codes), a wzory podają strony [Obciążenie śniegiem](algo-snow), [Obciążenie wiatrem](algo-wind) i [Obciążenia użytkowe](algo-imposed).

=== snow | Obciążenie śniegiem według normy | dach śnieg zaspa zaspy sk współczynnik kształtu
> Śnieg na dachu według PN-EN 1991-1-3: kształt dachu, strefa, zaspy, zaspy wyjątkowe, nawisy i barierki przeciwśnieżne.

## Śnieg na dachu według normy {#roof way snow}
W zakładce {Śnieg} okna {Obciążenia normowe} należy wybrać kształt dachu i podać wymiary; program poda każdy układ obciążenia, którego wymaga norma. Sposób ten jest właściwy dla typowych dachów oraz gdy wymagany jest raport z odniesieniami do punktów normy.

1. Ustawić strefę i wysokość A – z [mapy](location) albo ręcznie.
2. Wybrać kształt dachu i wpisać wymiary.
3. Wybrać wystawienie terenu (współczynnik Ce), a dla ogrzewanych dachów szklanych współczynnik termiczny Ct.
4. Obejrzeć układy obciążenia pod modelem: równomierny i z zaspami.
5. Kliknąć {Dodaj do projektu}.

Przypadek można potem wydrukować albo [ułożyć na modelu konstrukcji](loads-project).

## Kształty dachów {#shapes ref snow}
| Kształt | Układy obciążenia |
| --- | --- |
| {Płaski} | równomierny; z attyką albo przeszkodą także zaspy przy niej |
| {Jednopołaciowy} | równomierny |
| {Dwupołaciowy} | (i) równomierny, (ii) i (iii) połowa śniegu na jednej połaci; połacie mogą mieć różne kąty |
| {Wielopołaciowy} | (i) równomierny, (ii) śnieg zebrany w koszach |
| walcowy | równomierny i trójkątne zaspy po jednej stronie |
| przy wyższej budowli | równomierny i zaspa od wiatru oraz od śniegu zsuwającego się z wyższego dachu |

![Te same kształty na modelu, z obciążeniem narysowanym na dachu](snow-shapes)

![Zaspa przy wyższej budowli](snow-taller) ![Zaspy za attyką](snow-parapet)

## Zaspy wyjątkowe {#exceptional howto snow}
Należy włączyć {Wyjątkowe} w karcie budynku. Udostępnia to dodatkowe elementy: przybudówka, zadaszenie nad drzwiami, przeszkoda, attyka przy okapie albo na szczycie. Są liczone według Załącznika B z ustaleniami polskiego załącznika krajowego, dają osobne przypadki wyjątkowe i nie zmieniają trwałych.

![Zaspa wyjątkowa za attyką przy okapie](snow-exceptional)

## Nawis śnieżny i barierki {#overhang howto snow}
Nawis na krawędzi (6.3) program dodaje automatycznie dla miejsc powyżej 300 m n.p.m. i w strefie 4. Siła na barierki (6.4) pojawia się po włączeniu {Barierki przeciwśnieżne lub attyka przy okapie}; śnieg nie może się wtedy zsunąć, więc μ wynosi co najmniej 0,8.

## Inny okres powrotu {#return howto snow}
Dla obiektów tymczasowych można podać średni okres powrotu inny niż 50 lat. Program zastępuje wtedy sk wartością sn z Załącznika D w całym obliczeniu. Załącznik jest informacyjny, więc wartość trzeba uzgodnić z właściwymi władzami albo inwestorem.

Wzory są na stronie [Jak liczone jest obciążenie śniegiem](algo-snow).

## Dane wejściowe i ich znaczenie {#data ref snow}
^ Dane obciążenia śniegiem
| Dana | Wpływa na | Uwagi |
| --- | --- | --- |
| strefa, wysokość A | $s_k$ | z lokalizacji |
| ukształtowanie terenu | $C_e$: 0,8, 1,0 lub 1,2 | wystawiony na wiatr, normalny, osłonięty |
| współczynnik termiczny | $C_t \le 1$ | tylko ogrzewane budynki z dachami szklanymi |
| kąt nachylenia połaci | $\mu_1$, $\mu_2$ | $\mu_1$ maleje powyżej 30° |
| barierki przeciwśnieżne, attyka przy okapie | $\mu_1 \ge 0,8$ | śnieg nie może się zsunąć |
| wysokość uskoku, przeszkody lub attyki | współczynnik i długość zaspy | mierzona od dachu, a nie od terenu |
| średni okres powrotu | $s_n$ zamiast $s_k$ | co najmniej 5 lat |

## Rząd wielkości {#check concept snow}
Wynik można od razu skontrolować: na dachu płaskim lub o małym nachyleniu, w normalnych warunkach terenowych, obciążenie równomierne wynosi $0,8 s_k$, czyli od 0,56 kN/m² w strefie 1 do co najmniej 1,6 kN/m² w strefie 5. Przy zaspie współczynnik może być nawet pięciokrotnie większy. W lekkiej konstrukcji dachu zaspa zwykle decyduje o płatwiach, a układ równomierny – o dźwigarach głównych.

=== wind | Obciążenie wiatrem budynków | wiatr parcie ssanie cpe cpi qp teren orografia
> Wiatr na ścianach i dachu według PN-EN 1991-1-4: pola, ciśnienie zewnętrzne i wewnętrzne, teren, wzgórza i tarcie.

![Pola obciążenia wiatrem na budynku](codes-wind-3d)

## Wiatr na budynku według normy {#building way wind}
W zakładce {Wiatr} okna {Obciążenia normowe} należy wybrać kształt budynku i podać wymiary; program dzieli ściany i dach na pola z normy i podaje ciśnienie na każdym. Sposób ten jest właściwy dla budynków o typowych kształtach.

1. Ustawić strefę i wysokość – z [mapy](location) albo ręcznie.
2. Wybrać kształt i wpisać wymiary.
3. Wybrać kategorię terenu.
4. Wybrać kierunek wiatru θ i wariant współczynników (parcie albo ssanie na dachu).
5. Wybrać sposób wyznaczenia ciśnienia wewnętrznego.
6. Kliknąć {Dodaj do projektu}; powtórzyć dla pozostałych kierunków.

Dostępne są dachy płaskie (o krawędziach ostrych, zaokrąglonych, mansardowych albo z attyką), jedno-, dwu-, cztero- i wielospadowe, łukowe, kopuły i wiaty.

![Formularz obciążenia wiatrem](wind-form)

![Kształty budynków z polami parcia (czerwone) i ssania (niebieskie)](wind-shapes)

## Ciśnienie wewnętrzne {#cpi howto wind}
Są trzy metody z normy:

- {+0,2 i −0,3 (niekorzystniejsza)} – gdy układ otworów nie jest znany,
- {wg wskaźnika otworów μ} – z udziału otworów w ścianach, na których jest ssanie,
- {ściana dominująca} – gdy jedna ściana ma co najmniej dwa razy więcej otworów niż pozostałe.

## Kierunek i pora roku {#cdir howto wind}
Jeżeli orientacja budynku nie jest znana, pozostaw {dowolny kierunek (c_dir = 1,0)}. Po wybraniu sektora 30° współczynnik kierunkowy pochodzi z Tablicy NA.2 dla danej strefy, a model pokazuje różę wiatrów. Sektor to strona, z której wieje wiatr.

![Wybrany sektor wiatru i strony świata wokół budynku](wind-rose)

## Wzgórza, sąsiedzi, teren {#terrain howto wind}
Opcje w karcie {Teren}:

- **Orografia** – wzgórze albo skarpa z wysokością, nachyleniem i położeniem budynku; teren jest rysowany w skali.
- {Teren niższej kategorii od strony nawietrznej (NA.16)} – uwzględnia się otwarty teren w pobliżu budynku.
- {Budynek ponad dwa razy wyższy w sąsiedztwie (Załącznik A.4)} – wartość szczytową przyjmuje się z większej wysokości.
- {Wysokość przemieszczenia h_dis – teren kategorii IV (Załącznik A.5)} – gęsta zabudowa przesuwa profil wiatru w górę.

![Budynek na wzgórzu w rzeczywistej skali](wind-hill)

## Dalsze części obciążenia wiatrem {#more howto wind}
Raport podaje też współczynnik konstrukcyjny cₛcd budynków wyższych niż 15 m, tarcie wzdłuż długich ścian i dachów, obciążenie attyki oraz ciśnienia na powłokach ścian wielowarstwowych.

Wzory są na stronie [Jak liczone jest obciążenie wiatrem](algo-wind).

## Kategorie terenu {#categories ref wind}
^ Kategorie terenu (Tablice 4.1 i NA.3)
| Kategoria | Opis | $z_0$ [m] | $z_{min}$ [m] |
| --- | --- | --- | --- |
| 0 | morze, obszar przybrzeżny otwarty na morze | 0,003 | 1 |
| I | jeziora, obszary z pomijalną roślinnością i bez przeszkód | 0,01 | 1 |
| II | niska roślinność, pojedyncze przeszkody odległe o co najmniej 20 swoich wysokości | 0,05 | 2 |
| III | wsie, tereny podmiejskie, lasy | 0,3 | 5 |
| IV | co najmniej 15 % powierzchni zabudowane budynkami o średniej wysokości ponad 15 m | 1,0 | 10 |

Kategoria dotyczy terenu po stronie nawietrznej na znacznej długości, a nie bezpośredniego otoczenia budynku. W razie wątpliwości po stronie bezpiecznej jest kategoria o niższym numerze.

## Potrzebne kierunki i warianty {#directions concept wind}
Dla symetrycznego budynku prostokątnego na ogół wystarczają dwa kierunki, θ = 0° i 90°; w innych przypadkach potrzebne są także przeciwne. Dla tego samego pola dachu norma podaje zarówno ssanie, jak i parcie: każdy wariant jest osobnym przypadkiem obciążenia. Wraz z ciśnieniem wewnętrznym +0,2 i −0,3 daje to dla dachu dwuspadowego do ośmiu przypadków na jeden kierunek. W kombinacjach wykluczają się one wzajemnie.

Ciśnienia normowe odnoszą się do pól obciążenia 10 m² i większych ($c_{pe,10}$). Dla okładzin i ich łączników o polu 1 m² obowiązują większe wartości $c_{pe,1}$; pole podaje się w formularzu.

=== wind-structures | Wiatr na ogrodzeniach, tablicach, kominach i kratownicach | ogrodzenie tablica komin maszt kratownica flaga kula walec współczynnik siły
> Wiatr na konstrukcje inne niż budynki, w tej samej zakładce obciążeń normowych.

## Wiatr na konstrukcji innej niż budynek {#structure way wind}
W zakładce {Wiatr} należy wybrać konstrukcję z tej samej listy {Rodzaj}, na której są kształty budynków; formularz pokaże dane wymagane przez normę. Wynikiem jest ciśnienie, obciążenie na metr albo siła, narysowane na modelu.

| Konstrukcja | Punkt | Wynik |
| --- | --- | --- |
| Ściany wolno stojące, ogrodzenia | 7.4.1, 7.4.2 | ciśnienie netto w polach A–D, osłonięcie inną ścianą |
| Tablice | 7.4.3 | siła i jej mimośród |
| Elementy prostokątne i o ostrych krawędziach | 7.6, 7.7 | obciążenie na metr |
| Wielokąty foremne | 7.8 | obciążenie na metr |
| Walce kołowe, kominy | 7.9 | ciśnienie na obwodzie albo obciążenie na metr |
| Kule | 7.10 | siły Fx, Fz |
| Kratownice | 7.11 | siła na pręty |
| Flagi | 7.12 | siła |

![Konstrukcje na modelu](wind-structures)

## Smukłość i współczynnik konstrukcyjny {#factor concept wind}
Zmniejszenie ze względu na swobodny koniec ψλ (7.13) program wyznacza z długości i wypełnienia. Współczynnik cₛcd liczony jest według Załącznika B, procedura 1, z podanej częstotliwości drgań n₁ i tłumienia; dla komina kołowego spełniającego 6.2(1)d wynosi 1.

> Mosty, rusztowania i Załącznik E (wzbudzanie wirowe) nie są objęte programem.

=== imposed | Obciążenia użytkowe | obciążenie zmienne strop kategoria biuro magazyn parking wózek widłowy bariera ścianki działowe
> Charakterystyczne obciążenia stropów, dachów, magazynów, ruchu i barier według PN-EN 1991-1-1.

![Zakładka obciążeń użytkowych](codes-use)

## Obciążenie użytkowe według normy {#category way imposed}
W zakładce {Użytkowe} należy wybrać rodzaj powierzchni, potem kategorię i opis; program pokazuje zakres z normy i od razu przyjmuje wartość zalecaną. Można wpisać inną, ale nie mniejszą niż dolna granica Tablicy 6.2.

## Przestawne ścianki działowe {#partitions howto imposed}
Dla stropów kategorii A–D należy wybrać ciężar ścianki na metr. Program dodaje 0,5, 0,8 albo 1,2 kN/m² dla ścianek do 1, 2 i 3 kN/m. Cięższe ścianki należy uwzględnić w ich rzeczywistym położeniu.

## Redukcja dla dużej powierzchni i wielu kondygnacji {#reduction howto imposed}
Należy podać powierzchnię A przypadającą na element (αA) albo liczbę kondygnacji n nad słupem lub ścianą (αn). Program proponuje redukcję tylko tam, gdzie dopuszcza ją norma. W kombinacjach nie wolno należy stosować jednocześnie αn i ψ₀ dla obciążenia towarzyszącego.

![Współczynnik redukcji αA dla kategorii A i B](svg:imposed-alpha)

## Wózki, pojazdy i bariery {#special howto imposed}
Oprócz obciążeń równomiernych są osie wózków widłowych FL1–FL6 ze współczynnikiem dynamicznym opon, pojazdy w garażach (kategorie F i G), dachy (H oraz I, gdy są użytkowane jak A–G) i siły na bariery parkingów według Załącznika B.

Zasady są na stronie [Jak wyznaczane są obciążenia użytkowe](algo-imposed). Najniekorzystniejszy układ przęseł opisuje [Obciążenia użytkowe strefami](pattern-loads).

## Przykład {#example concept imposed}
Strop biurowy, kategoria B, ze ściankami działowymi o ciężarze 1,8 kN na metr, oparty na belce zbierającej obciążenie z 40 m².

1. Zalecana wartość z Tablicy 6.2 wynosi $q_k$ = 3,0 kN/m².
2. Ścianki o ciężarze do 2,0 kN/m zastępuje się obciążeniem 0,8 kN/m², co daje 3,8 kN/m².
3. Współczynnik redukcyjny wynosi $\alpha_A = 5/7 · 0,7 + 10/40 = 0,75$.
4. Obciążenie belki wynosi $0,75 · 3,8 = 2,85$ kN/m².

Samą płytę wymiaruje się na niezredukowane 3,8 kN/m². Obciążenie skupione $Q_k$ sprawdza się osobno; nie działa ono łącznie z równomiernym.

=== own-loads | Obciążenia własne | ciężar własny warstwy stałe wykończenie zestawienie suma posadzka
> Moduł sumuje obciążenia stałe i inne podane przez użytkownika oraz dokumentuje sposób ich obliczenia i źródła.

![Okno obciążeń własnych](lab)

## Własna wartość z obliczeniem {#own way own snow wind imposed}
Okno {Obciążenia → Obciążenia własne} służy do wpisywania i sumowania dowolnych obciążeń. Sposób ten jest właściwy dla ciężaru warstw i wyposażenia oraz dla wartości od producenta, z archiwalnego projektu albo z innego źródła niż normy w programie.

1. Kliknąć {Dodaj obciążenie ręcznie} i wpisać nazwę, wartość i jednostkę albo {Dodaj z bazy materiałów…} i wybrać z [bazy](materials).
2. Dodać wymiary: grubość zamienia kN/m³ na kN/m², a szerokość i długość – dalej na kN/m i kN.
3. Użyć mnożnika dla kilku jednakowych przedmiotów, na przykład 12 belek na palecie.
4. Odczytać sumę pod listą i kliknąć {Dodaj do projektu}.

## Wymiary i jednostki {#units concept own}
| Jednostka wartości | Wymiary, które można dodać |
| --- | --- |
| kN/m³ | grubość, szerokość, długość |
| kN/m² | szerokość, długość |
| kN/m | długość |
| kN | żadne |

Każdy wymiar obniża jednostkę o jeden metr. Wszystkie pozycje muszą mieć ostatecznie tę samą jednostkę; w przeciwnym razie program wyświetla ostrzeżenie, a listy nie można dodać do projektu. Można też podawać momenty kNm i kNm/m.

## Wartość z formuły {#formula howto own formula}
Wartość może pochodzić z arkusza, który otwiera przycisk *fx* w polu albo skrót Ctrl+G. Zobacz [Formuły](formulas).

## Zachowanie pozycji na później {#todb howto own material}
{Dodaj do bazy} zapisuje pozycję wpisaną ręcznie w bazie użytkownika, z kategorią i źródłem. Niedawno użyte przypadki są dostępne w oknie {Ostatnio dodane}.

## Przykład {#example concept own}
^ Warstwy podłogi
| Warstwa | Ciężar objętościowy [kN/m³] | Grubość [m] | Obciążenie [kN/m²] |
| --- | --- | --- | --- |
| terakota | 21,0 | 0,02 | 0,420 |
| wylewka | 24,0 | 0,05 | 1,200 |
| styropian, 10 cm | – | – | 0,050 |
| razem | – | – | 1,670 |

Suma jest wartością charakterystyczną obciążenia stałego. W oknie obliczeń można ją [powiązać z obciążeniem płyty](loads#link), dzięki czemu późniejsza zmiana warstwy przenosi się na model. Ciężaru płyty konstrukcyjnej nie należy tu wpisywać, jeżeli w modelu włączony jest ciężar własny.

=== materials | Baza materiałów | ciężar objętościowy gęstość warstwy kategoria edycja własne materiały
> Ciężary materiałów, warstw i profili stalowych, które można przeszukiwać, edytować i uzupełniać.

![Baza z grupami](materials)

## Szukanie materiału {#find howto material own}
Należy wpisać dowolną część nazwy; kilka słów zawęża wynik, a polskie litery można pisać bez znaków. Podwójne kliknięcie dodaje pozycję do obciążeń własnych.

Zakres z normy jest opisany słowami; do obliczeń przyjmowana jest górna granica.

## Co jest w bazie {#content ref material}
- Tablice A.1–A.12 normy PN-EN 1991-1-1: materiały budowlane, składowane i ciecze,
- typowe warstwy i wykończenia,
- walcowane i gięte na zimno profile stalowe z ciężarem na metr.

## Edycja bazy {#edit howto material}
Każda pozycja ma {Edytuj}, {Duplikuj} i {Usuń}. Pozycje i grupy przeciągać za uchwyt ⠿, aby zmienić kolejność, a w prawo – aby utworzyć podgrupę. Podwójne kliknięcie zmienia nazwę.

Zmiany nie są zapisywane automatycznie: oznacza je „*” w tytule, a zapisuje {Plik bazy}. Przy zamykaniu okna z niezapisanymi zmianami pojawia się pytanie o zapis.

## Kilka baz {#several howto material}
{Plik bazy} otwiera też listę baz użytkownika: można robić kopie, zmieniać nazwy i wybrać domyślną. Bazy dostarczonej z programem nie można zmienić – jej zawartość zawsze można przywrócić. Bazę można zapisać do pliku i wczytać na innym komputerze.

> Materiały konstrukcji (sztywność, wytrzymałość, grunty) wybiera się w oknie obliczeń – zobacz [Materiały i przekroje](sections).

## Format pliku {#format ref material files}
Baza jest plikiem tekstowym (UTF-8), który można wymieniać między użytkownikami. Nagłówek w nawiasach kwadratowych rozpoczyna kategorię; podkategorie rozdziela ` / `. Każda pozycja zajmuje jeden wiersz:

```
[Kategoria / Podkategoria]
nazwa ; wartość ; jednostka ; źródło
```

^ Pola pozycji
| Pole | Zawartość |
| --- | --- |
| wartość | liczba lub zakres; z zakresu przyjmuje się górną granicę |
| jednostka | kN/m³, kN/m², kN/m lub kN |
| źródło | norma, tablica, producent; można pominąć |

Wiersze rozpoczynające się od `#` są komentarzami.

=== formulas | Formuły w obciążeniach własnych | arkusz obliczenia wzór wyrażenie matematyka zmienna fx
> Arkusz zapisuje obliczenie obciążenia w notacji matematycznej, z kontrolą jednostek; jego ostatni wynik staje się wartością pozycji.

![Okno formuły](formula)

## Pisanie wzoru {#write howto formula own}
Należy otworzyć arkusz przyciskiem *fx* w polu wartości albo Ctrl+G. Kliknąć puste miejsce i wpisać wzór. Enter kończy obszar i zaczyna nowy poniżej.

| Wpisujesz | Dostajesz |
| --- | --- |
| `a = 5` | zmienną a (pierwsze użycie nazwy ją definiuje) |
| `a*b =` | wynik |
| `/` | ułamek |
| `^`, `_` | potęgę, indeks dolny |
| `\`, Ctrl+`\` | pierwiastek kwadratowy, pierwiastek dowolnego stopnia |
| `'` | jednostkę: `25'kN/'m^3` |
| `if(` | warunek z dwoma wynikami |
| `"` | komentarz |
| Ctrl+G | literę grecką zamiast łacińskiej przed kursorem |

{Pomoc} w oknie pokazuje wszystkie klawisze na arkuszu.

## Kolejność obliczeń {#order concept formula}
Obszary są czytane z góry na dół i od lewej do prawej, więc zmienna działa tylko poniżej swojej definicji. Wartością obciążenia jest ostatni wynik ze znakiem „=”. Błąd w którymkolwiek obszarze unieważnia pozycję.

## Jednostki {#units howto formula}
Jednostki są sprawdzane: metrów nie można dodać do kiloniutonów. Kliknięcie jednostki wyniku pozwala wpisać inną tego samego rodzaju. Nieznana nazwa po `'` jest traktowana jako jednostka użytkownika, na przykład `'szt`. Jednostka końcowego wyniku ustala jednostkę obciążenia.

## Funkcje {#functions ref formula}
sin, cos, tan, cot, asin, acos, atan, ln, log, exp, min, max, sqrt, root i |x|. Kąty bez jednostki są w radianach; `30'deg` to stopnie. Porównania łączy się słowami *and*, *or*, *xor*.

Arkusz trafia na wydruk dokładnie tak, jak go widać.

## Przykład {#example howto formula}
Obciążenie płytą betonową grubości 12 cm, pokazane na rysunku okna:

1. `g = 25'kN/'m^3` określa ciężar objętościowy.
2. `h = 0,12'm` określa grubość.
3. `q = g*h` określa obciążenie.
4. `q =` pokazuje wynik, 3 kN/m².

Jednostka wyniku kN/m² przechodzi do pozycji na liście. Jeżeli grubość zostanie wpisana jako `12'cm`, wynik się nie zmieni, ponieważ jednostki tego samego wymiaru są przeliczane.
