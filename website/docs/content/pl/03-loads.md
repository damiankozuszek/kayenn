=== code-loads | Obciążenia normowe | śnieg wiatr użytkowe formularz okno eurokod norma
> Jedno okno z trzema zakładkami – użytkowe, śnieg i wiatr – w którym wartości wynikają tylko z danych, o które pyta norma.

Otwórz {Obciążenia → Obciążenia normowe}. Wypełnij formularz; wyniki, wzory i model 3D przeliczają się w trakcie pisania. {Model 3D} otwiera model w osobnym oknie, {Dodaj do projektu} dodaje przypadek do projektu.

![Formularz obciążenia śniegiem z wynikami](codes-snow)

## Dlaczego niektórych wartości nie da się wpisać {#strict concept snow wind imposed codes}
Okno przyjmuje tylko to, co norma pozostawia do wyboru. Na przykład bazowe ciśnienie prędkości wiatru wynika ze strefy i wysokości, a ciśnienie wewnętrzne tylko z metod normy. Dlatego przy poprawnie podanych danych wynik jest zgodny z normą. Dowolne wartości wpisuje się w [obciążeniach własnych](own-loads).

## Co dostajesz {#results concept snow wind imposed}
Każda wartość jest charakterystyczna, z krokami pośrednimi i punktami normy. Raport przypadku można przeczytać na karcie, na wydruku albo jako tekst poleceniem `RESULTS`.

## Dodanie obciążenia do projektu {#add howto snow wind imposed}
Najpierw ustaw lokalizację projektu, żeby strefy były właściwe. Wypełnij formularz, kliknij {Dodaj do projektu} i przejdź do następnego przypadku: okno zostaje otwarte z Twoimi danymi. Żeby zmienić przypadek później, użyj {Edytuj} na jego karcie.

=== snow | Obciążenie śniegiem według normy | dach śnieg zaspa zaspy sk współczynnik kształtu
> Śnieg na dachu według PN-EN 1991-1-3: kształt dachu, strefa, zaspy, zaspy wyjątkowe, nawisy i barierki przeciwśnieżne.

## Śnieg na dachu według normy {#roof way snow}
W zakładce {Śnieg} okna {Obciążenia normowe} wybierz kształt dachu i podaj wymiary; program poda każdy układ obciążenia, którego wymaga norma. To sposób dla typowych dachów i wtedy, gdy potrzebny jest raport z punktami normy.

1. Ustaw strefę i wysokość A – z [mapy](location) albo ręcznie.
2. Wybierz kształt dachu i wpisz wymiary.
3. Wybierz wystawienie terenu (współczynnik Ce), a dla ogrzewanych dachów szklanych współczynnik termiczny Ct.
4. Obejrzyj układy obciążenia pod modelem: równomierny i z zaspami.
5. Kliknij {Dodaj do projektu}.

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
Włącz {Wyjątkowe} w karcie budynku. Pojawią się dodatkowe elementy: przybudówka, zadaszenie nad drzwiami, przeszkoda, attyka przy okapie albo na szczycie. Są liczone według Załącznika B z ustaleniami polskiego załącznika krajowego, dają osobne przypadki wyjątkowe i nie zmieniają trwałych.

![Zaspa wyjątkowa za attyką przy okapie](snow-exceptional)

## Nawis śnieżny i barierki {#overhang howto snow}
Nawis na krawędzi (6.3) program dodaje sam dla miejsc powyżej 300 m n.p.m. i w strefie 4. Siła na barierki (6.4) pojawia się po włączeniu {Barierki przeciwśnieżne lub attyka przy okapie}; śnieg nie może się wtedy zsunąć, więc μ wynosi co najmniej 0,8.

## Inny okres powrotu {#return howto snow}
Dla obiektów tymczasowych można podać średni okres powrotu inny niż 50 lat. Program zastępuje wtedy sk wartością sn z Załącznika D w całym obliczeniu. Załącznik jest informacyjny, więc wartość trzeba uzgodnić z właściwymi władzami albo inwestorem.

Wzory są na stronie [Jak liczone jest obciążenie śniegiem](algo-snow).

=== wind | Obciążenie wiatrem budynków | wiatr parcie ssanie cpe cpi qp teren orografia
> Wiatr na ścianach i dachu według PN-EN 1991-1-4: pola, ciśnienie zewnętrzne i wewnętrzne, teren, wzgórza i tarcie.

![Pola obciążenia wiatrem na budynku](codes-wind-3d)

## Wiatr na budynku według normy {#building way wind}
W zakładce {Wiatr} okna {Obciążenia normowe} wybierz kształt budynku i podaj wymiary; program dzieli ściany i dach na pola z normy i podaje ciśnienie na każdym. To sposób dla budynków o typowych kształtach.

1. Ustaw strefę i wysokość – z [mapy](location) albo ręcznie.
2. Wybierz kształt i wpisz wymiary.
3. Wybierz kategorię terenu.
4. Wybierz kierunek wiatru θ i wariant współczynników (parcie albo ssanie na dachu).
5. Wybierz sposób wyznaczenia ciśnienia wewnętrznego.
6. Kliknij {Dodaj do projektu}; powtórz dla pozostałych kierunków.

Dostępne są dachy płaskie (o krawędziach ostrych, zaokrąglonych, mansardowych albo z attyką), jedno-, dwu-, cztero- i wielospadowe, łukowe, kopuły i wiaty.

![Formularz obciążenia wiatrem](wind-form)

![Kształty budynków z polami parcia (czerwone) i ssania (niebieskie)](wind-shapes)

## Ciśnienie wewnętrzne {#cpi howto wind}
Są trzy metody z normy:

- {+0,2 i −0,3 (niekorzystniejsza)} – gdy układ otworów nie jest znany,
- {wg wskaźnika otworów μ} – z udziału otworów w ścianach, na których jest ssanie,
- {ściana dominująca} – gdy jedna ściana ma co najmniej dwa razy więcej otworów niż pozostałe.

## Kierunek i pora roku {#cdir howto wind}
Gdy nie wiadomo, jak budynek jest obrócony, zostaw {dowolny kierunek (c_dir = 1,0)}. Po wybraniu sektora 30° współczynnik kierunkowy pochodzi z Tablicy NA.2 dla danej strefy, a model pokazuje różę wiatrów. Sektor to strona, z której wieje wiatr.

![Wybrany sektor wiatru i strony świata wokół budynku](wind-rose)

## Wzgórza, sąsiedzi, teren {#terrain howto wind}
Opcje w karcie {Teren}:

- **Orografia** – wzgórze albo skarpa z wysokością, nachyleniem i położeniem budynku; teren jest rysowany w skali.
- {Teren niższej kategorii od strony nawietrznej (NA.16)} – decyduje otwarty teren blisko budynku.
- {Budynek ponad dwa razy wyższy w sąsiedztwie (Załącznik A.4)} – wartość szczytowa jest brana z większej wysokości.
- {Wysokość przemieszczenia h_dis – teren kategorii IV (Załącznik A.5)} – gęsta zabudowa unosi profil wiatru.

![Budynek na wzgórzu w prawdziwej skali](wind-hill)

## Dalsze części obciążenia wiatrem {#more howto wind}
Raport podaje też współczynnik konstrukcyjny cₛcd budynków wyższych niż 15 m, tarcie wzdłuż długich ścian i dachów, obciążenie attyki oraz ciśnienia na powłokach ścian wielowarstwowych.

Wzory są na stronie [Jak liczone jest obciążenie wiatrem](algo-wind).

=== wind-structures | Wiatr na ogrodzeniach, tablicach, kominach i kratownicach | ogrodzenie tablica komin maszt kratownica flaga kula walec współczynnik siły
> Wiatr na konstrukcje inne niż budynki, w tej samej zakładce obciążeń normowych.

## Wiatr na konstrukcji innej niż budynek {#structure way wind}
W zakładce {Wiatr} wybierz konstrukcję z tej samej listy {Rodzaj}, na której są kształty budynków; pola zmienią się na te, których potrzebuje norma. Wynikiem jest ciśnienie, obciążenie na metr albo siła, narysowane na modelu.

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
W zakładce {Użytkowe} wybierz rodzaj powierzchni, potem kategorię i opis; program pokazuje zakres z normy i od razu przyjmuje wartość zalecaną. Można wpisać inną, ale nie mniejszą niż dolna granica Tablicy 6.2.

## Przestawne ścianki działowe {#partitions howto imposed}
Dla stropów kategorii A–D wybierz ciężar ścianki na metr. Program dodaje 0,5, 0,8 albo 1,2 kN/m² dla ścianek do 1, 2 i 3 kN/m. Cięższe trzeba przyjąć w ich rzeczywistym miejscu.

## Redukcja dla dużej powierzchni i wielu kondygnacji {#reduction howto imposed}
Podaj powierzchnię A przypadającą na element (αA) albo liczbę kondygnacji n nad słupem lub ścianą (αn). Program proponuje redukcję tylko tam, gdzie dopuszcza ją norma. W kombinacjach nie wolno stosować jednocześnie αn i ψ₀ dla obciążenia towarzyszącego.

![Współczynnik redukcji αA dla kategorii A i B](svg:imposed-alpha)

## Wózki, pojazdy i bariery {#special howto imposed}
Oprócz obciążeń równomiernych są osie wózków widłowych FL1–FL6 ze współczynnikiem dynamicznym opon, pojazdy w garażach (kategorie F i G), dachy (H oraz I, gdy są użytkowane jak A–G) i siły na bariery parkingów według Załącznika B.

Zasady są na stronie [Jak wyznaczane są obciążenia użytkowe](algo-imposed). Najniekorzystniejszy układ przęseł opisuje [Obciążenia użytkowe strefami](pattern-loads).

=== own-loads | Obciążenia własne | ciężar własny warstwy stałe wykończenie zestawienie suma posadzka
> Lista warstw i rzeczy, które sumują się w jedno obciążenie, razem z obliczeniem i źródłami.

![Okno obciążeń własnych](lab)

## Własna wartość z obliczeniem {#own way own snow wind imposed}
W {Obciążenia → Obciążenia własne} wpiszesz samodzielnie dowolne obciążenie i zsumujesz je z innymi. To sposób dla ciężaru warstw i wyposażenia oraz dla wartości od producenta, z archiwalnego projektu albo z innego źródła niż normy w programie.

1. Kliknij {Dodaj obciążenie ręcznie} i wpisz nazwę, wartość i jednostkę albo {Dodaj z bazy materiałów…} i wybierz z [bazy](materials).
2. Dodaj wymiary: grubość zamienia kN/m³ na kN/m², szerokość i długość prowadzą dalej do kN/m i kN.
3. Użyj mnożnika dla kilku jednakowych rzeczy, na przykład 12 belek na palecie.
4. Odczytaj sumę pod listą i kliknij {Dodaj do projektu}.

## Wymiary i jednostki {#units concept own}
| Jednostka wartości | Wymiary, które można dodać |
| --- | --- |
| kN/m³ | grubość, szerokość, długość |
| kN/m² | szerokość, długość |
| kN/m | długość |
| kN | żadne |

Każdy wymiar obniża jednostkę o jeden metr. Wszystkie pozycje muszą skończyć w tej samej jednostce; w przeciwnym razie program ostrzega i listy nie da się dodać do projektu. Można też podawać momenty kNm i kNm/m.

## Wartość z formuły {#formula howto own formula}
Wartość może pochodzić z arkusza: kliknij *fx* w polu albo naciśnij Ctrl+G. Zobacz [Formuły](formulas).

## Zachowanie pozycji na później {#todb howto own material}
{Dodaj do bazy} zapisuje pozycję wpisaną ręcznie w Twojej bazie, z kategorią i źródłem. Niedawno użyte przypadki wracają z okna {Ostatnio dodane}.

=== materials | Baza materiałów | ciężar objętościowy gęstość warstwy kategoria edycja własne materiały
> Ciężary materiałów, warstw i profili stalowych, które można przeszukiwać, edytować i uzupełniać.

![Baza z grupami](materials)

## Szukanie materiału {#find howto material own}
Wpisz dowolną część nazwy; kilka słów zawęża wynik, a polskie litery można pisać bez znaków. Podwójne kliknięcie dodaje pozycję do obciążeń własnych.

Zakres z normy jest opisany słowami; do obliczeń przyjmowana jest górna granica.

## Co jest w bazie {#content ref material}
- Tablice A.1–A.12 normy PN-EN 1991-1-1: materiały budowlane, składowane i ciecze,
- typowe warstwy i wykończenia,
- walcowane i gięte na zimno profile stalowe z ciężarem na metr.

## Edycja bazy {#edit howto material}
Każda pozycja ma {Edytuj}, {Duplikuj} i {Usuń}. Pozycje i grupy przeciągaj za uchwyt ⠿, żeby zmienić kolejność, a w prawo – żeby utworzyć podgrupę. Podwójne kliknięcie zmienia nazwę.

Nic nie zapisuje się samo: tytuł pokazuje „*”, a zmiany zapisuje {Plik bazy}. Przy zamykaniu okna z niezapisanymi zmianami program pyta.

## Kilka baz {#several howto material}
{Plik bazy} otwiera też listę Twoich baz: można robić kopie, zmieniać nazwy i wybrać domyślną. Bazy samego programu nie da się zepsuć – jej zawartość zawsze można przywrócić. Bazę można zapisać do pliku i wczytać na innym komputerze.

> Materiały konstrukcji (sztywność, wytrzymałość, grunty) wybiera się w oknie obliczeń – zobacz [Materiały i przekroje](sections).

=== formulas | Formuły w obciążeniach własnych | arkusz obliczenia wzór wyrażenie matematyka zmienna fx
> Arkusz, na którym pisze się wzory jak na papierze; jego ostatni wynik staje się wartością obciążenia.

![Okno formuły](formula)

## Pisanie wzoru {#write howto formula own}
Otwórz arkusz przyciskiem *fx* w polu wartości albo Ctrl+G. Kliknij puste miejsce i pisz. Enter kończy obszar i zaczyna nowy poniżej.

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
Jednostki są sprawdzane: metrów nie da się dodać do kiloniutonów. Kliknięcie jednostki wyniku pozwala wpisać inną tego samego rodzaju. Nieznana nazwa po `'` jest Twoją własną jednostką, na przykład `'szt`. Jednostka końcowego wyniku ustala jednostkę obciążenia.

## Funkcje {#functions ref formula}
sin, cos, tan, cot, asin, acos, atan, ln, log, exp, min, max, sqrt, root i |x|. Kąty bez jednostki są w radianach; `30'deg` to stopnie. Porównania łączy się słowami *and*, *or*, *xor*.

Arkusz trafia na wydruk dokładnie tak, jak go widać.
