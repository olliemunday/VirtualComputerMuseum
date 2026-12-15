# Sources registry (round 1)

## Sources examined

| URL / file | what | status | reason | round |
|---|---|---|---|---|
| https://www.stevenf.com/unna/apple/documentation/DataSheets/Newton100DS.pdf | Apple MP100 datasheet | used | primary dims/weight; first try stevenf.com (no www) ECONNRESET, www worked | 1 |
| https://www.macdat.net/files/pdf/apple/servicesource/newton_1xx.pdf | Apple Service Source 1xx | used | primary dims, layout notes; exploded view not read | 1 |
| https://splorp.github.io/newton-faq/newton-faq-hardware.html (mirror newtonfaq.com) | Newton FAQ hardware | used | H1000 = OMP or MP100, only OS differs; RAM 640KB | 1 |
| https://everymac.com/systems/apple/messagepad/stats/newton_mp_100.html | EveryMac specs | used | dims/weight cross-check | 1 |
| https://commons.wikimedia.org (File:* pages, see inventory) | photos, SVG | used | licences read via API | 1 |
| https://www.computerhistory.org/collections/catalog/102633649 | CHM H1000 record | trimmed | JS-rendered; weight 1 lb, 1x4.5x7 in, MP100 marking in battery bay (via search snippet) | 1 |
| https://collection.sciencemuseumgroup.org.uk/objects/co409514 | Science Museum MessagePad | failed | HTTP 403; images CC BY-NC-SA per search snippet (non-commercial, avoid) | 1 |
| https://americanhistory.si.edu (NMAH 1999.0290.01 via Commons description) | H1000 object record | used | 18.2x11.4x2.4 cm, CC0 | 1 |
| https://www.theregister.co.uk/2007/06/29/ft_newton_messagepad | The Register | used (snippet only) | 18.4x11.3x1.9 cm, 408 g | 1 |
| https://wiki.mobileread.com/wiki/Newton | MobileRead | rejected | 1.4 lb weight outlier unexplained | 1 |
| https://www.techrepublic.com/pictures/cracking-open-the-apple-newton/2 | H1000 teardown text | used (snippet only) | battery bay on bottom, 2 external + 5 internal screws; images not fetched | 1 |
| https://www.computerhistory.org/revolution/mobile-computing/18/319/1754 | CHM revolution | not opened | search hit only | 1 |
| https://www.turbosquid.com/3d-models/apple-newton-messagepad-120-2203979 | paid 3D model | rejected | MP120, wrong variant, commercial | 1 |
| https://zenodo.org/records/10386159 | Objaverse MessagePad model | not downloaded | CC BY-NC-SA, variant unknown | 1 |
| https://forums.macrumors.com/threads/my-ode-to-the-messagepad.2418874 | forum Fusion 360 build | not opened | possible measurements lead | 1 |
| Google Patents / Justia (D337986, D338456, D332777) | Apple design patents 1993 | failed | titles unverified, no Newton patent confirmed | 1 |
| Commons rainbow logo, logowik/cdnlogo/seeklogo Newton logo | logos | used (Commons) / rejected (logo farms) | logo farms licence unclear; Newton wordmark SVG not found | 1 |

## Search queries run
1. Apple Newton MessagePad 100 H1000 dimensions weight specifications
2. Newton MessagePad design patent Apple D 1993 personal digital assistant
3. Wikimedia Commons Apple Newton MessagePad 100 photo
4. Newton MessagePad Original vs MessagePad 100 differences case ROM 1.3 label
5. Newton MessagePad original back panel battery compartment photo underside teardown disassembly
6. Apple rainbow logo SVG Wikimedia Commons "Apple Computer Logo rainbow.svg"
7. Newton light bulb logo SVG Apple Newton logo vector
8. patents.google.com USD design patent Apple Computer "personal digital assistant" 1993 Newton hand-held computer Brunner Ive
9. Newton MessagePad 3D model STL Thingiverse OR Sketchfab OR GrabCAD
10. Commons API: Newton MessagePad; Apple Computer Logo rainbow svg; Newton Apple logo svg lightbulb; MessagePad rear back; MessagePad 100 back; Newton MessagePad stylus; Newton PCMCIA card; Category:Apple_Newton


# Round 2 additions

## Sources examined (round 2)

| URL / file | what | status | reason | round |
|---|---|---|---|---|
| refs/servicesource_newton_1xx.pdf pages 12, 13, 15, 16, 23 (rendered to refs/servicesource_p*.png via swift PDFKit) | Service Source exploded view and specs | used | p23 = isometric exploded view of PDA, battery, PCMCIA, stylus; p12 shows 0.30 mm pitch is MP110/120 only; 23 pages total, no rear-panel or dimensioned drawing | 2 |
| https://commons.wikimedia.org/w/api.php (list=search 'Newton MessagePad', 'Apple Newton back', 'Newton MessagePad bottom', 'Apple Newton MessagePad rear battery', 'Apple Newton logo', 'Newton MessagePad patent'; prop=imageinfo for 17 files) | Commons search and licences | used | found Retrocomputing-on-the-green set (rear), Colour logo, Alza front, Schlumberger (different variant); licences read from extmetadata (saved refs/commons_api_round2.json) | 2 |
| Commons File:MessagePad Retrocomputing on the green (4736528397) and 5 siblings | Flickr set by one uploader, CC BY 2.0 | used (downloaded, viewed) | only clean rear of an H1000 found | 2 |
| Commons File:Colour Apple Newton Logo.JPG | badge macro, CC BY-SA 4.0 | used | | 2 |
| Commons File:Alza Prazska trznice Apple Newton.jpg | MP100 front high-angle, CC0 | used | | 2 |
| Commons File:Newton Schlumberger.jpg | Schlumberger Newton, grey case with flip lid | rejected | different variant (MP110-class) | 2 |
| Commons File:Newton MessagePad 120 opened.JPG, ...120 stylus.JPG, ... 120 (52397269255/23065179404).jpg | MP120 | downloaded one (opened) only for family comparison; not used | different case | 2 |
| https://cf.psl.msu.edu/gallery/mp100.htm | MSU gallery MP100 | failed | Cloudflare 'Attention Required' challenge, not bypassed | 2 |
| https://www.techrepublic.com/pictures/cracking-open-the-apple-newton/1..10 (curl) | TechRepublic gallery | failed | all 10 pages return a 4.5 KB bot-block stub, no images; Wayback has no snapshot of /3 | 2 |
| https://www.computerhistory.org/collections/catalog/102633879 and other CHM catalog ids from search | CHM H1000 records | not opened | search snippet only: FCC ID BCGH1000, Made in Japan, model number on back (consistent with rear label) | 2 |
| https://tidbits.com/1993/08/23/under-the-messagepads-hood/ | 1993 teardown article | snippet only | backup lithium cell interlock with battery pack | 2 |
| https://discussions.apple.com/thread/122311 | reset button visible when battery door removed | snippet only | | 2 |
| https://treasures.scss.tcd.ie/hardware/TCD-SCSS-T.20170830.010/... (fetched, text read) | TCD catalog | rejected | MessagePad 2000, wrong model | 2 |
| https://www.electronixandmore.com/misc/index.php?item=86 | H1000 blurb | read | no usable photos/dims; text matches (August 1993, 640 KB, 336x240) | 2 |
| https://patents.google.com/xhr/query (assignee Apple Computer, before 1995, type DESIGN, various q) | design patent search | used | found USD366463 (handheld computer housing, Ive/Moller, MP110/120) and USD368079 (stylus); no OMP/MP100 design patent surfaced; Brunner list contains laptops only | 2 |
| https://patents.google.com/patent/USD366463/en, USD368079/en, and PDFs on patentimages.storage.googleapis.com | patent text and drawings | used (downloaded) | MP110/120 housing, not MP100 | 2 |
| https://patents.google.com/patent/USD346357/en | guess from a law review snippet | rejected | automotive mirror, unrelated | 2 |
| https://en.wikipedia.org/wiki/File:Apple_Newton_logo.svg and upload.wikimedia.org/wikipedia/en/e/e7/Apple_Newton_logo.svg | Newton bulb logo SVG | used (downloaded) | non-free logo, trademark; reference only | 2 |
| https://www.stevenf.com/unna, newtonpedia and splorp.github.io photo pages | named in brief | not found by search | web search surfaced no rear/bottom photo pages from these sites | 2 |

## Search queries run (round 2)
11. Apple Newton MessagePad back battery door underside photo original MessagePad H1000 rear
12. Newton MessagePad design patent Apple "Personal digital assistant" USD 1993 Brunner
13. patents.google.com "ornamental design for a personal digital assistant" Apple Computer 1994 Design Patent Des. Newton MessagePad inventors
14. Newton lightbulb logo vector svg "Newton" Apple PDA wordmark light bulb pen logo
15. Newton MessagePad original H1000 back case photos battery door rubber feet newtonpedia OR splorp OR unna OR flickr
16. Apple Computer design patent 1993 OR 1994 "Brunner" "Newton" "hand-held" OR "handheld" computer ornamental design Des. 3
17. Commons API searches: Newton MessagePad back OR rear OR bottom OR battery; Apple Newton back; Newton MessagePad bottom; Apple Newton MessagePad rear battery; Apple Newton logo; Newton MessagePad patent
18. Google Patents xhr: assignee Apple Computer design before 1995 with q = computer, housing, portable, stylus/handheld/notepad, inventor Brunner


# Round 3 additions

## Sources examined (round 3)

| URL / file | what | status | reason | round |
|---|---|---|---|---|
| https://www.techrepublic.com/pictures/cracking-open-the-apple-newton/2 and /3 (built-in browser) | teardown gallery | failed | HTTP 404 'Page not found' in a real browser; gallery removed | 3 |
| https://web.archive.org/web/2023/https://www.techrepublic.com/pictures/cracking-open-the-apple-newton/2/ | Wayback copy | refused | blocked by the tool permission layer; not retried | 3 |
| https://cf.psl.msu.edu/gallery/mp100.htm (built-in browser) | MSU gallery | refused | navigation denied; not retried | 3 |
| https://forums.macrumors.com/threads/my-ode-to-the-messagepad.2418874 (browser) | forum Fusion 360 build | read | MP110/120/130 project, no dimensions or files, rejected | 3 |
| Commons API: Category:MessagePad 100, Category:Apple Newton, searches (top, OMP, H1000, side, PCMCIA, stylus, box, case); imageinfo for new files | Commons listings | used | new files: Prague MessagePad (CC0), Wroclaw Newton (CC BY 4.0), flash card, T-shirt, Apple Inc Mosaic, Mac OS X sync (800x600, not downloaded). API 429 once, spaced calls | 3 |
| Commons File:Apple Museum (Prague) MessagePad.jpg | front photo with stylus | used (downloaded) | key find: stylus length and rectification test | 3 |
| Commons File:Apple Newton w zasobach muzeum Gry i Komputery Minionej Ery we Wroclawiu.jpg | MessagePad with flap | downloaded, rejected for geometry | lid hinges present, variant unclear | 3 |
| https://collection.ingenium.ca/en/id/2005.0118.002 | Ingenium stylus record | read | MP110 stylus 10 cm, storage dims; rejected, images CC BY-NC | 3 |
| https://collection.sciencemuseumgroup.org.uk/objects/co8384614 and co409514 (curl, search snippets) | Science Museum | failed (403) / snippets | 180 x 105 x 18 mm (device or case, ambiguous); images CC BY-NC-SA, not used | 3 |
| https://www.computerhistory.org/collections/catalog/102633879 and 102678193, 102625032, 102633642, 102661977, 102619076 | CHM records | partly read | 102633879 = H1000 with stylus, case, CR2032; H1000 / FCC BCGH1000. Others are MP110, comms system, or numbers only. Dimensions not in static HTML; image host s3.us-west-1.wasabisys.com returned 403 | 3 |
| https://dashboard.si.edu/object/apple-newton-messagepad-model-h1000:nmah_552319 | NMAH record | failed | Cloudflare challenge; no dims in snippet | 3 |
| https://artsandculture.google.com/asset/apple-newton-messagepad-mod-h-1000/qgFW9KUdseZvGw | Heinz Nixdorf MuseumsForum H1000 | read | JS page, no dimensions extracted | 3 |
| https://oldcomputers.net/apple-newton.html (browser) | specs and photos | read | H1000 text, Sharp-made; photos 200 to 600 px, copyright reserved, not downloaded | 3 |
| https://computermuseum-dev.uwaterloo.ca/index.php/Detail/objects/2977 and uwaterloo.ca blog | Waterloo | read | MP2000 and MP110, rejected | 3 |
| https://www.theregister.com/2010/07/26/newton_messagepad_120 | MP120 teardown | fetched, not used | MP120, wrong case | 3 |
| https://microsoft.com/buxtoncollection/detail.aspx?id=30 | Buxton collection | failed | HTTP 403 | 3 |
| cooperhewitt.org objects/18733519, museutic.uib.es/fitxacomponent/663 | museum records | failed | timeouts | 3 |
| https://www.flickr.com/groups/newtons/ | Flickr group | not opened | search hit only; no per-photo CC H1000 top/bottom views found via search | 3 |
| Google search: wordmark SVG (logotyp.us, cdnlogo, seeklogo, iconape) | logo farms | rejected | licence unclear, EPS-only, wrong 'Newton' brands | 3 |
| TurboSquid MP120, GrabCAD/Thingiverse/Printables searches | 3D | none usable | paid MP120; MP2000 battery tray STLs only | 3 |

## Search queries run (round 3)
19. Newton MessagePad original stylus length mm dimensions
20. Newton MessagePad H1000 thickness OR depth 0.75 inch OR 1 inch museum collection measurements stylus
21. Commons API (varied): Newton MessagePad top; Newton OMP original MessagePad; MessagePad H1000; Apple Newton side view; Newton MessagePad PCMCIA; Apple Newton stylus; Newton MessagePad box; Newton MessagePad case; categories Apple Newton, MessagePad 100
22. Newton lightbulb logo wordmark vector SVG free download typeface
23. Newton MessagePad original teardown photos battery bay back cover removed screws ifixit flickr mac-classic lowendmac
24. MessagePad 3D model STEP STL blend GrabCAD printables original OMP
25. Apple Newton MessagePad dimensions drawing case manual carrying case dimensions stylus accessory
26. flickr Apple Newton MessagePad original H1000 top edge PCMCIA slot CC
27. americanhistory.si.edu Apple Newton MessagePad Model H1000 1999.0290.01 depth stylus
