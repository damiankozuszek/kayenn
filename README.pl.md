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

**KAYENN** to pakiet MES dla inżynierów konstrukcji. Liczy pręty, powłoki i bryły 3D w jednym modelu – od prostej belki
po uplastycznienie, kontakt, duże przemieszczenia, etapy budowy, symulację wiatru, przepływ ciepła i grunt.

Wszystko jest w jednym **projekcie**: obliczenia, obciążenia śniegiem, wiatrem i użytkowe według norm, obciążenia własne
oraz wspólny wydruk.

> [!NOTE]
> Obliczenia metodą elementów skończonych są nowością wersji 0.3.0 i wciąż są testowane – ważne wyniki porównaj z innym
> programem albo obliczeniem ręcznym. Interfejs jest po **angielsku** (domyślnie) i po **polsku** – menu *Język*.
> Części normowe opierają się na polskich wydaniach Eurokodów z Załącznikami Krajowymi (PN-EN).

## Obliczenia metodą elementów skończonych

### Model

- Pręty, powłoki i bryły 3D połączone w jednej siatce; żebra pod płytami, przeguby, podpory sprężyste.
- Rysujesz go w programie albo wczytujesz z AutoCADa (DXF; DWG wymaga AutoCADa lub darmowego ODA File Converter).
- Własny generator siatki: czworokąty i trójkąty na powłokach, czworościany drugiego rzędu w bryłach, lokalne zagęszczenia.
- Stal, beton, drewno i grunty z bazy, kształtowniki katalogowe albo własne przekroje.

### Analizy

| | |
|---|---|
| **Statyka** | liniowa albo nieliniowa, z obciążeniem zwiększanym aż do zniszczenia |
| **Materiał** | uplastycznienie brył, powłok i prętów, grunty (Mohr–Coulomb), pękanie betonu |
| **Kontakt** | części, które dociskają się, ślizgają z tarciem i odrywają – np. stopa na gruncie |
| **Pręty w bryłach** | poślizg zbrojenia w betonie, pali i gwoździ w gruncie |
| **Duże przemieszczenia** | cięgna, wyboczenie i przeskok smukłych konstrukcji |
| **Stateczność** | wyboczenie liniowe prętów, powłok i brył |
| **Drgania** | częstotliwości i postacie drgań własnych |
| **Etapy budowy** | elementy, podpory, napinane cięgna i obciążenia, które pojawiają się i znikają |
| **Ciepło** | przepływ ustalony i zmienny w czasie, naprężenia termiczne |
| **Woda w gruncie** | filtracja ze swobodnym zwierciadłem znajdowanym przez program |

### Obciążenia modelu

- Wpisane, pobrane z przypadków śniegu i wiatru w projekcie albo **policzone**: symulacja opływu powietrza wokół
  rzeczywistego kształtu budynku i zawiewania śniegu.
- Kombinacje według PN-EN 1990, obciążenie użytkowe układane strefami, obwiednie wyników.

### Dodatki

- **Płyty i ściany żelbetowe** – wymagane zbrojenie, szerokość rys, ugięcie, ścinanie, przebicie przy słupach,
  ścianach i siłach skupionych, trzpienie układane przez program tam, gdzie beton nie wystarcza, redystrybucja momentów, wyboczenie ścian, zakotwienie i zakłady prętów według PN-EN 1992-1-1,
  odporność ogniowa według PN-EN 1992-1-2.
- **Belki i słupy żelbetowe** – zbrojenie podłużne i strzemiona, dwukierunkowe zginanie z siłą podłużną, ścinanie, skręcanie,
  słupy smukłe, szerokość rys i ugięcie według PN-EN 1992-1-1.
- **Pręty stalowe** – klasy przekrojów, nośność, wyboczenie, zwichrzenie, ugięcie i dobór profilu według PN-EN 1993-1-1;
  ceowniki, kątowniki i zetowniki gięte na zimno według PN-EN 1993-1-3. Długości wyboczeniowe z wyboczenia całej konstrukcji.
- **Pręty drewniane** – nośność, stateczność, ugięcie chwilowe i końcowe drewna litego i klejonego według PN-EN 1995-1-1,
  odporność ogniowa według PN-EN 1995-1-2.
- **Stateczność zboczy** – redukcja wytrzymałości sprawdzana metodą Bishopa, woda gruntowa, gwoździe, kotwy
  i geosyntetyki, PN-EN 1997-1.

### Wyniki

- Mapy, deformacje i animacje na modelu 3D, przekroje przez płyty i bryły z wynikami w płaszczyźnie cięcia, wykresy wzdłuż prętów, odczyt w punkcie.
- Kilka okien jednych obliczeń, każde z własną wielkością, kombinacją i widokiem.
- **21 projektów przykładowych** jest w programie – *Plik → Przykłady* (także w folderze [`examples/`](examples/)); otwórz jeden z nich i naciśnij *Oblicz*.

## Obciążenia

- **Śnieg, wiatr i obciążenia użytkowe** według PN-EN 1991-1-1, 1991-1-3 i 1991-1-4 – budynki, wiaty, ściany wolno
  stojące, tablice, kominy, kratownice i inne, na modelu 3D, przy każdej wartości punkt normy, tablica lub wzór.
- **Mapa stref** – wskazujesz lokalizację, a program ustawia strefy śniegu i wiatru oraz wysokość nad poziomem morza.
- **Obciążenia własne** – z bazy materiałów z ponad dwoma tysiącami kształtowników stalowych albo z formuł
  z jednostkami, zapisanych jak w matematyce.
- **Walidacja z normami** – 635 porównań z obliczeniami ręcznymi, wszystkie zgodne:
  [dokument walidacyjny](validation/walidacja_pl.md). Moduły obliczeniowe porównano z obliczeniami ręcznymi innymi metodami:
  [walidacja modułu MES](validation/walidacja_mes_pl.md).

To zawsze **wartości charakterystyczne**; współczynniki γ i ψ pojawiają się dopiero w kombinacjach modelu konstrukcji.

## Projekt i wydruk

- Obciążenia i obliczenia w jednym pliku `.kayenn`: na liście, którą grupujesz, porządkujesz i powielasz.
- Wydruk z wynikami, ich podstawą i rysunkami 3D, także jako dokument do edytora tekstu.
- Cofanie i ponawianie wszędzie oraz konsola z poleceniem dla każdej funkcji.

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

## Licencja i wsparcie

KAYENN jest darmowym oprogramowaniem open source na licencji [MIT](LICENSE); składniki zewnętrzne wymieniono
w [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Oprogramowanie udostępniane jest „tak jak jest”, bez gwarancji –
wyniki należy weryfikować z normami.

Chcesz pomóc? Testuj program i [zgłaszaj problemy](../../issues/new/choose); zob. [CONTRIBUTING.md](CONTRIBUTING.md).
Jeśli uważasz, że projekt jest wart rozwijania, możesz go też wesprzeć materialnie – przycisk **Sponsor**
w repozytorium.

---

Informacje dla programistów (uruchamianie ze źródeł, testy, budowanie pakietów): [DEVELOPMENT.md](DEVELOPMENT.md).
