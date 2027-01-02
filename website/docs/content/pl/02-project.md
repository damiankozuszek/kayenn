=== main-window | Główne okno | menu start lista projektu interfejs
> Lista wszystkiego, co jest w projekcie, i menu, z których otwiera się pozostałe okna.

Główne okno otwiera się jako pierwsze, także po podwójnym kliknięciu pliku projektu. Tytuł pokazuje nazwę projektu. Pozostałe okna należą do niego: są zawsze nad nim, a jedno kliknięcie na pasku zadań minimalizuje i przywraca wszystkie razem.

## Menu {#menus where general}
- {Plik} – nowy projekt, otwieranie, zapis, {Przykłady}, {Informacje o projekcie…}, {Otwórz w edytorze tekstu}, {Drukuj…} i {Opcje…}.
- {Edycja} – cofanie i ponawianie zmian w projekcie.
- {Widok} – [konsola](console).
- {Obciążenia} – okna [obciążeń normowych](code-loads), [obciążeń własnych](own-loads) i {Ostatnio dodane…}. Zaznaczenie przy pozycji oznacza, że okno jest otwarte.
- {Obliczenia} – nowe [obliczenia](calc-window).
- {Język} – język interfejsu. Zmienia się od razu, bez ponownego uruchamiania.
- {O programie} – wersja, aktualizacje i założenia do obliczeń.

![Menu głównego okna](menus)

## Okna nie blokują się nawzajem {#windows concept general}
Obciążenia normowe, mapa, obliczenia i podgląd wydruku mogą być otwarte jednocześnie, także na kilku monitorach. Na odpowiedź czekają tylko krótkie pytania.

## Cofanie i ponawianie {#undo howto undo}
Ctrl+Z cofa, a Ctrl+Y (albo Ctrl+Shift+Z) ponawia – w każdym oknie. Każde ma własną historię: projekt, formularz obciążeń normowych, obciążenia własne, baza materiałów i każde obliczenia. W trakcie pisania Ctrl+Z najpierw cofa to, co wpisano w polu.

Po cofnięciu do stanu zapisanego program nie pyta już o zapis.

=== cases | Przypadki, grupy i widoki | karta grupa kolejność numer drukowany roboczy duplikuj nazwa ostatnio dodane viewport
> Każde obciążenie i obliczenia dodane do projektu stają się kartą; tu opisano, jak karty otwierać, edytować, układać i grupować.

![Rozwinięta karta z modelem i raportem](main-card)

## Karta przypadku {#card where cases}
Kartę rozwija strzałka po lewej. W środku są podgląd 3D, przełączniki widoku i raport.

- **{Edytuj}** otwiera przypadek w osobnym panelu. {Zakończ edycję} wprowadza zmiany do projektu; okno dodawania nowych obciążeń działa niezależnie.
- **{Duplikuj}** robi kopię poniżej, **{Usuń}** usuwa przypadek.
- **Podwójne kliknięcie nazwy** pozwala ją zmienić.
- **Kliknięcie wymiaru** na podglądzie zmienia ten wymiar budynku.

Podgląd reaguje na kółko dopiero po kliknięciu; wcześniej kółko przewija listę.

![Przypadki w grupach; jeden tylko roboczy, nie do druku](cases-groups)

## Kolejność przypadków {#order howto cases groups}
Przeciągnij przypadek za uchwyt ⠿. W górę i w dół zmieniasz kolejność; w prawo wkładasz przypadek do grupy powyżej albo do nowej grupy; w lewo wyjmujesz go o poziom wyżej.

Numery wynikają z położenia: 1, 2, a w grupie 2.1, 2.2.

## Zaznaczanie i grupowanie {#groups howto cases groups}
Kliknięcie zaznacza przypadek, Ctrl+kliknięcie dokłada kolejny, Shift+kliknięcie zaznacza zakres. Potem kliknij prawym przyciskiem i wybierz utworzenie grupy albo przeciągnij wszystkie w prawo. {Usuń zaznaczone} usuwa zaznaczone przypadki.

Kliknięcie nagłówka grupy prawym przyciskiem pozwala zmienić nazwę, dodać podgrupę, rozwiązać grupę albo usunąć ją razem z przypadkami.

## Przypadki drukowane i robocze {#printed concept cases report}
Każdy przypadek i każda grupa ma pole „drukowany”. Przypadek bez tego zaznaczenia zostaje w projekcie, ale nie trafia na wydruk, a jego numer dostaje literę: po 2.1 jest 2.1A. Dzięki temu numeracja na wydruku nie ma luk.

## Kilka widoków jednego przypadku {#viewports howto cases view3d}
Kliknij podgląd rozwiniętej karty prawym przyciskiem i wybierz {Duplikuj}, żeby dostać kolejny widok tego samego przypadku. Każdy widok ma własny kierunek i przełączniki, i każdy trafia na wydruk. Kreskowana ramka pokazuje, co zostanie wydrukowane.

## Ponowne użycie przypadku {#recent way cases snow wind imposed own}
Przycisk {Ostatnio dodane} nad listą pokazuje 12 ostatnich przypadków dodanych w dowolnym projekcie – jako karty z modelami. {Dodaj} kopiuje przypadek do bieżącego projektu i przelicza go dla jego lokalizacji, wysokości i stref.

![Ostatnio dodane przypadki z przyciskiem {Dodaj}](recent)

=== location | Lokalizacja i strefy obciążeń | mapa adres działka wysokość npm strefa położenie współrzędne
> Jedno miejsce na mapie ustala strefę śniegową, strefę wiatrową i wysokość n.p.m. dla całego projektu.

![Mapa ze strefami śniegowymi](map)

## Ustawienie lokalizacji {#set howto location snow wind}
Otwórz {Plik → Informacje o projekcie…} i kliknij {Wybierz na mapie…}. Miejsce znajdziesz na trzy sposoby:

1. kliknij mapę,
2. wpisz adres ({Adres}),
3. wpisz działkę ewidencyjną ({Działka}): nazwę obrębu i numer działki albo pełny identyfikator.

Potwierdź przyciskiem {Zatwierdź lokalizację}. Strefy i wysokość przechodzą do wszystkich przypadków projektu i do obu okien obciążeń normowych.

![Informacje o projekcie z lokalizacją](projectinfodialog)

## Strefa i wysokość wpisane ręcznie {#manual howto location snow wind}
Strefę i wysokość A można zmienić w formularzu śniegu i wiatru. Wartość inna niż z mapy jest oznaczona na czerwono z dopiskiem. {Przywróć} wraca do wartości z mapy.

## Skąd pochodzą strefy {#source algo location snow wind}
Granice zdigitalizowano z Rys. NB.1 normy PN-EN 1991-1-3 i Rys. NA.1 normy PN-EN 1991-1-4, więc ich dokładność to około 3–5 km. W pobliżu granicy program ostrzega; dla śniegu załącznik krajowy (NB1.7) dopuszcza w pasie 10 km średnią z obu stref – ustaw ją, wybierając strefę ręcznie.

Wysokość pochodzi z modelu terenu Copernicus przez usługę Open-Meteo, mapa z OpenStreetMap, a działki z usługi ULDK. W terenie pagórkowatym sprawdź wysokość, bo siatka modelu terenu jest rzadka.

=== report | Raport i wydruk | drukowanie pdf word odt eksport nagłówek
> Raport zbiera drukowane przypadki z rysunkami, tabelami i założeniami; można go wydrukować, zapisać jako PDF albo edytować w edytorze tekstu.

## Wydruk albo PDF {#print howto report}
Wybierz {Plik → Drukuj…} (Ctrl+P). Podgląd pokazuje cały dokument; stamtąd drukujesz albo wybierasz systemową drukarkę PDF. Polecenie `PRINT plik.pdf` zapisuje PDF od razu.

Nazwa projektu jest w nagłówku każdej strony. Ustawia się ją w {Plik → Informacje o projekcie…}.

![Strony gotowego wydruku](printout)

## Edycja raportu w edytorze tekstu {#edit howto report}
Wybierz {Plik → Otwórz w edytorze tekstu} (Ctrl+E). Program zapisuje raport jako plik `.odt` i otwiera go w domyślnym edytorze, gdzie dodasz dane biura, uwagi i podpisy.

## Obliczenia w raporcie {#calc howto report results}
W oknie obliczeń ustaw widok, który chcesz pokazać, i wybierz {Plik → Dodaj do raportu}. Każde wywołanie dodaje jeden rysunek z tabelą i opisem. Obliczenia muszą być wcześniej zapisane w projekcie.

## Co jest w raporcie {#content concept report}
- **Obciążenia normowe** – dane, wzory z podstawionymi wartościami, tabele wyników z punktami normy i rysunki modelu.
- **Obciążenia własne** – każda pozycja z obliczeniem i źródłem oraz suma.
- **Obliczenia** – wybrany widok, największe wartości, kombinacje oraz tabela założeń z punktem normy albo publikacją, z której każde pochodzi. To, co nie wynika z normy, jest oznaczone jako założenie twórcy programu.

Wszystkie obciążenia podawane przez program są wartościami charakterystycznymi, bez współczynników częściowych γ i kombinacyjnych ψ. Wartości obliczeniowe pojawiają się dopiero w kombinacjach w oknie obliczeń.

=== view3d | Widok 3D | obracanie zbliżenie przesuwanie kostka kamera mysz model
> Obracanie, zbliżanie i ustawianie widoku z wybranej strony działa tak samo w każdym widoku 3D programu.

## Poruszanie się po modelu {#move howto view3d}
- **Obrót** – przeciąganie lewym przyciskiem. Samo kliknięcie, bez ruchu, zaznacza.
- **Przesunięcie** – przeciąganie środkowym przyciskiem albo lewym z klawiszem Shift.
- **Zbliżenie** – kółko, w stronę punktu pod kursorem. Ten punkt staje się też środkiem obrotu.

W obliczeniach podwójne kliknięcie środkowym przyciskiem dopasowuje do okna wszystko, co widoczne.

## Kostka widoku {#cube howto view3d}
Kostka w prawym górnym rogu obraca model. Kliknij ścianę – widok na wprost, krawędź – widok między dwiema ścianami, narożnik – widok izometryczny. Domek nad kostką przywraca widok domyślny.

## Co pokazują widoki obciążeń {#toggles where view3d snow wind}
![Śnieg na dachu narysowany w skali](codes-snow-3d)

Przełączniki nad widokiem włączają i wyłączają obciążenia, etykiety, wymiary pól, wymiary budynku i orografii. Grubość warstwy jest proporcjonalna do obciążenia: dla wiatru czerwony dociska, niebieski odrywa. Kliknięcie wymiaru pozwala go zmienić.

## Widok działa wolno albo jest pusty {#engine howto view3d trouble}
Modele 3D rysuje karta graficzna. Gdy sterownik sprawia kłopoty, wyłącz {Rysuj modele 3D kartą graficzną (VTK)} w {Plik → Opcje…} albo użyj polecenia `RENDERER BASIC`. Prostszy silnik pokazuje to samo, tylko wolniej przy dużych modelach.

=== console | Konsola i polecenia | wiersz poleceń klawiatura wpisywanie historia skrypt
> Wszystko, co da się kliknąć, da się też wpisać; konsola pokazuje, jakie polecenie robi to, co właśnie zrobiono.

## Wpisywanie poleceń {#type howto console}
Po prostu zacznij pisać w dowolnym oknie, gdy kursor nie stoi w polu tekstowym. Wiersz pojawia się w lewym dolnym rogu razem z listą pasujących poleceń. Tab uzupełnia nazwę, Enter wykonuje, Esc anuluje.

Bez argumentów polecenie pyta o nie po kolei. Z argumentami wykonuje się od razu:

```
PROJECTNAME Dom w Gdyni
FIELD s_L 12
CALCADD BAR 0;0;3 6;0;3
```

Argumenty ze spacjami bierze się w cudzysłów. ↑ i ↓ przywołują wcześniejsze polecenia.

![Konsola z wpisanymi poleceniami](console)

## Nauka poleceń przy pracy {#learn howto console}
Każda czynność w oknach jest zapisywana w konsoli jako polecenie, które robi to samo. Całą historię otwiera {Widok → Konsola}. `HELP` wypisuje polecenia, a `HELP` z nazwą (albo nazwa i `HELP`) objaśnia jedno z nich.

Nazwy poleceń są takie same w każdym języku interfejsu. Wszystkie są na stronie [Polecenia](commands).

## Jak długo widać wpisy {#stay howto console options}
Wpis znika po 10 sekundach. `CONSOLE TIME 30` zmienia czas (0 – wpisy zostają), `CONSOLE LINES 5` liczbę wierszy.

=== options | Opcje i skróty klawiaturowe | ustawienia język kolory silnik preferencje konfiguracja
> Język, kolory map, silnik rysowania i własne skróty klawiaturowe.

![Okno opcji](optionsdialog)

## Zmiana języka {#language howto language options}
Język wybiera się w menu {Język}. Wszystkie otwarte okna zmieniają się od razu. Własne nazwy i zawartość bazy materiałów nie są tłumaczone.

## Zmiana kolorów map {#colours howto colours options results}
Wybierz {Plik → Opcje…} albo {Widok → Kolory map} w obliczeniach. Są dwa zestawy:

- **Od bieli** – biel to zero, odcienie czerwonego to wartości dodatnie, niebieskiego ujemne. Ten sam odcień oznacza tę samą odległość od zera.
- **Tęcza** – od niebieskiego dla najmniejszej do czerwonego dla największej wartości.

Można też wybrać, czy kolory i wartości rosną razem z animacją.

## Zmiana skrótów klawiaturowych {#shortcuts howto shortcuts options}
W {Plik → Opcje…} kliknij {Edytuj skróty klawiaturowe}. Plik otworzy się w edytorze tekstu; każdy wiersz łączy klawisze z poleceniem:

```
Ctrl+P, *PRINT
Ctrl+F9, *PROJECTNAME Nowa nazwa
ll, *LABLIST
```

Lewa strona z „+” albo klawisz F1–F12 to skrót; wszystko inne to skrót literowy wpisywany w konsoli. Zmiana działa zaraz po zapisaniu pliku, a błędy są zgłaszane w konsoli. {Przywróć domyślne skróty klawiaturowe} wraca do pliku początkowego, a Twój zachowuje jako `shortcuts.bak`.

Domyślne skróty są na stronie [Skróty klawiaturowe](shortcuts).
