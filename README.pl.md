# KAYENN

[English](README.md) | **Polski**

<p align="center"><img src="branding/kayenn_wordmark.svg" alt="KAYENN" width="520"></p>

> [!WARNING]
> ⚠️ **Program w intensywnym rozwoju** ⚠️
>
> KAYENN jest stale rozwijany – często pojawiają się nowe funkcje, a wraz z nimi mogą pojawiać się błędy,
> **także poważne, również w obliczeniach**. Każdy wynik sprawdź z normą i własnym doświadczeniem, zanim użyjesz go
> w projekcie. Program jest narzędziem pomocniczym i nie zastępuje odpowiedzialności projektanta.
>
> ⚠️ Znalezione błędy zgłaszaj w [Issues](../../issues) – to najszybszy sposób na ich poprawienie. ⚠️

**KAYENN** to program dla konstruktorów do wyznaczania obciążeń budynków i obliczania konstrukcji.

Pracujesz na **projekcie**: dodajesz przypadki obciążeń – śnieg, wiatr, obciążenia użytkowe, ciężar własny – a program
zbiera je na jednej liście, z rysunkami, obliczeniami i wydrukiem. Od wersji 0.3.0 liczy też konstrukcje
metodą elementów skończonych (MES).

> [!NOTE]
> Interfejs programu jest dostępny po **angielsku** (domyślnie) i po **polsku** – menu *Język*, zmiana działa od
> razu (od wersji 0.2.0). Obliczenia obciążeń opierają się na polskich
> wydaniach Eurokodów z Załącznikami Krajowymi (PN-EN); baza materiałów pozostaje po polsku.

## Co potrafi

> [!IMPORTANT]
> Obciążenia normowe i własne to zawsze **wartości charakterystyczne** – bez współczynników częściowych γ
> i kombinacyjnych ψ. Kombinacje oddziaływań (PN-EN 1990) układa dopiero okno obliczeń, dla modelu konstrukcji.

### Obciążenia normowe

- **Śnieg** wg PN-EN 1991-1-3 z Załącznikiem Krajowym – dachy płaskie, jednospadowe, dwuspadowe, wielospadowe
  i walcowe, dachy przylegające do wyższych budynków oraz dachy z attykami lub przeszkodami; zaspy, nawisy śnieżne
  i zaspy wyjątkowe.
- **Wiatr** wg PN-EN 1991-1-4 z Załącznikiem Krajowym – budynki z różnymi dachami (płaskie, jednospadowe,
  dwuspadowe, czterospadowe, wielospadowe, łukowe, kopuły) oraz wiaty; wszystkie kierunki wiatru i warianty
  parcie/ssanie.
- **Wiatr na inne konstrukcje** (zakładka Wiatr, lista Budowla – razem z kształtami budynków) – ściany wolno stojące i ogrodzenia, tablice, elementy
  konstrukcyjne (przekroje prostokątne, o ostrych krawędziach, wielokątne, walce kołowe), kule, kratownice i flagi,
  ze współczynnikiem konstrukcyjnym cₛcd (procedura 1).
- **Teren** – teren niższej kategorii od strony nawietrznej (NA.16), budynek ponad dwa razy wyższy w sąsiedztwie
  (A.4) i wysokość przemieszczenia w zabudowie (A.5).
- **Obciążenia użytkowe** wg PN-EN 1991-1-1 – kategorie powierzchni A–K i obciążenia poziome ścian, z zakresami
  normowymi i wartościami zalecanymi.
- **Mapa stref** śniegu i wiatru – wskazujesz lokalizację na mapie (także po numerze działki ewidencyjnej),
  a program ustawia strefę i wysokość nad poziomem morza.
- **Model 3D** budynku lub budowli z rozkładem obciążeń – obracanie i powiększanie, kostka widoków (z góry, z boku,
  z narożnika), z wymiarami, które możesz zmieniać kliknięciem.
- **Walidacja z normami** – każdy rodzaj obiektu porównany z obliczeniem ręcznym wykonanym ściśle według normy
  (635 porównań, wszystkie zgodne): [dokument walidacyjny](validation/walidacja_pl.md) i skrypty w
  [`validation/`](validation/).

### Obciążenia własne

- **Obciążenia powierzchniowe, liniowe i skupione** wpisywane ręcznie lub tworzone z **bazy materiałów**
  (ciężar objętościowy × grubość, szerokość, długość), z mnożnikiem, np. liczbą sztuk.
- **Formuły** we własnym oknie (przycisk **fx** w polu wartości, Ctrl+G): arkusz jak w SMath – ułamki,
  pierwiastki, potęgi i nawiasy zapisane jak w matematyce, zmienne (`:=`), litery greckie, jednostki po `'`
  (np. `25'kN/'m^3`) i komentarze w dowolnym miejscu arkusza. Program sprawdza jednostki (dodanie metrów do
  kiloniutonów jest błędem) i sam ustala jednostkę wyniku; w polu wartości jest tylko wynik, a na wydruku – cały
  arkusz.
- Baza zawiera wszystkie materiały z Załącznika A do PN-EN 1991-1-1, ciężary ponad dwóch tysięcy kształtowników
  stalowych (z „Tablic do projektowania konstrukcji metalowych”) i wiele materiałów wykończeniowych. Możesz ją
  dowolnie rozbudowywać i zmieniać, a każda pozycja pokazuje swoje źródło.
- Program sumuje pozycje i pilnuje, by wszystkie miały tę samą jednostkę.

### Obliczenia (metoda elementów skończonych)

Nowość w wersji 0.3.0, w trakcie testów – porównuj wyniki z innym programem albo obliczeniem ręcznym.

- **Model** z prętów, płyt i brył 3D, narysowany w programie albo wczytany z AutoCADa (DXF; DWG wymaga AutoCADa lub
  darmowego ODA File Converter); własny generator siatki; podpory, przeguby, okładziny przekazujące obciążenia na pręty.
- **Obciążenia** – wpisane, pobrane z projektu (strefy śniegu i wiatru położone na modelu) albo policzone: symulacja
  opływu wiatru i zawiewania śniegu wokół modelu. Kombinacje i obwiednie wg PN-EN 1990, obciążenia użytkowe strefami.
- **Analizy** – statyka, wyboczenie, częstotliwości drgań własnych, etapy budowy, ustalony i zmienny w czasie przepływ
  ciepła, filtracja wody w gruncie; nieliniowe: cięgna, uplastycznienie, zarysowanie, kontakt części, poślizg prętów
  w bryłach, duże przemieszczenia, nośność graniczna.
- **Dodatki** – zbrojenie, rysy i ugięcie płyt żelbetowych (PN-EN 1992-1-1) oraz stateczność zboczy (PN-EN 1997-1).
- Przykładowe projekty: [`przyklady/`](przyklady/).

### Projekt i wydruk

- Wszystkie przypadki w jednym pliku projektu `.kayenn` – można je edytować, duplikować i zmieniać ich kolejność.
- **Ostatnio dodane** – okno z ostatnio dodanymi przypadkami (z dowolnego projektu), z podglądem jak w projekcie
  (model 3D, raport) i dodawaniem jednym kliknięciem.
- Wydruk z podglądem: obliczenia, rysunki 3D i źródła wartości.

## Instalacja

Pobierz pakiet dla swojego systemu z [Releases](../../releases):

| System | Plik | Jak zainstalować |
|---|---|---|
| **Windows** 10 / 11 | `…-windows-x64-setup.exe` | uruchom instalator |
| | `…-windows-x64.zip` | wersja przenośna – rozpakuj i uruchom `KAYENN.exe` |
| **macOS** 12 lub nowszy | `…-macos-arm64.dmg` (Apple Silicon: M1, M2…) lub `…-macos-x64.dmg` (Intel) | otwórz i przeciągnij KAYENN do Programów |
| **Linux** (Ubuntu, Debian, Mint…) | `…_amd64.deb` | `sudo apt install ./kayenn_<wersja>_amd64.deb` |
| **Linux** (inne) | `…-linux-x86_64.tar.gz` | rozpakuj i uruchom `KAYENN/KAYENN` |

Program nie jest jeszcze podpisany cyfrowo, więc przy pierwszym uruchomieniu system może ostrzec o nieznanym
wydawcy:

- **Windows** – w oknie SmartScreen kliknij „Więcej informacji”, a następnie „Uruchom mimo to”.
- **macOS** – kliknij program prawym przyciskiem i wybierz „Otwórz”.

Program działa i wygląda tak samo w systemach Windows, macOS i Linux.

## Plany

Kolejne kierunki rozwoju – metody inżynierskie dla obciążeń własnych, wspólny format projektu i w dalszej
perspektywie obliczenia MES – opisano w [ROADMAP.md](ROADMAP.md).

## Licencja i wsparcie

KAYENN jest darmowym oprogramowaniem open source na licencji [MIT](LICENSE); składniki zewnętrzne wymieniono
w [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Oprogramowanie udostępniane jest „tak jak jest”, bez gwarancji –
wyniki należy weryfikować z normami.

Chcesz pomóc? Testuj program i [zgłaszaj problemy](../../issues/new/choose); zob. [CONTRIBUTING.md](CONTRIBUTING.md).
Jeśli uważasz, że projekt jest wart rozwijania, możesz go też wesprzeć materialnie – przycisk **Sponsor**
w repozytorium.

---

Informacje dla programistów (uruchamianie ze źródeł, testy, budowanie pakietów): [DEVELOPMENT.md](DEVELOPMENT.md).
