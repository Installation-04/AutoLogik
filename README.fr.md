<div align="center">

<img src="docs/images/banner.png" alt="AutoLogik : programmation d'automates assistée par IA" width="1200">

# AutoLogik

**Programmation d'automates (PLC) assistée par IA — local, simple, exportable.**

Décris la séquence en français, l'IA propose les tags et la logique, tu valides l'aperçu ladder, tu exportes vers **Studio 5000**, **TIA Portal** ou **Machine Expert**.

[![CI](https://github.com/Installation-04/AutoLogik/actions/workflows/ci.yml/badge.svg)](https://github.com/Installation-04/AutoLogik/actions/workflows/ci.yml)
[![Version](https://img.shields.io/github/v/release/Installation-04/AutoLogik?label=version&color=f5a524)](https://github.com/Installation-04/AutoLogik/releases/latest)
[![Licence AGPL-3.0](https://img.shields.io/badge/licence-AGPL--3.0-f5a524)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-local-003B57?logo=sqlite&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-.exe-0078D6?logo=windows&logoColor=white)

![Aperçu ladder](docs/screenshots/06-apercu-ia.png)

[English](README.md) · **Français**

</div>

> [!NOTE]
> **Logiciel en pré-version.** Les fichiers exportés suivent la documentation publique des fabricants et **n'ont pas encore été importés dans les vrais logiciels**. Voir [Formats et compatibilité](docs/compatibility.md) (en anglais).

> ⚠️ **Sécurité** : le code généré par IA doit toujours être relu, simulé et testé par une personne qualifiée avant toute mise en service. AutoLogik ne remplace ni les logiciels des fabricants, ni la validation de sécurité fonctionnelle.

## Fonctionnalités

- **Assistant IA** : décris la machine, reçois une proposition (tags + routines). Rien n'est écrit avant que tu cliques *Appliquer* — et c'est annulable. Tu choisis la portée : **programme complet**, **une routine** (ajoutée ou remplacée dans le programme) ou **une AOI** — le reste du programme est conservé. **Analyse** d'un programme existant (importé en L5X par exemple) : références croisées des tags, détection des tags orphelins, doubles écritures et verrouillages jamais déverrouillés, plus une revue par IA (générale, explication, sécurité, optimisation). **Devis** : téléverse un PDF (avec texte), DOCX, XLSX ou TXT, l'IA en tire l'étendue, les E/S, les questions à poser au client et des tags à ajouter. **Historique de versions** (instantanés nommés ou automatiques avant l'IA, comparaison ligne à ligne, restauration), **import d'une liste d'E/S** (CSV ou Excel : Nom, Adresse, Type, Description, DI/DO/AI/AO), **renommage d'un tag partout** (liste + code) et **documentation HTML imprimable** du programme (export → Imprimer en PDF). **Simulateur de ladder, de FBD et de texte structuré ST/SCL, avec tes propres AOI / blocs fonction** (onglet Logique → Simuler) : le courant s'allume en vert, tu bascules ou forces des entrées, temporisateurs et compteurs avancent ; modèle de balayage simplifié, **scénarios de test** rejouables avec chronogramme ; pas un émulateur de contrôleur (voir `docs/compatibility.md`).
- **Trois langages** : **ladder**, **FBD** et **ST**, chacun avec éditeur coloré et **aperçu graphique** en direct avant l'export (ladder en texte « Logix », FBD en texte de blocs).
- **Tes propres AOI** : crée des instructions réutilisables (paramètres, variables locales, logique en ladder / FBD / ST), appelle-les depuis tes routines, exporte-les seules en `.L5X` (Rockwell) ou comme blocs fonctionnels (Siemens FB, Schneider POU).
- **Liste des tags** éditable (type, E/S, adresse, valeur initiale, description) et **export CSV**.
- **Export** : Rockwell **L5X** (import Studio 5000) + CSV de tags, Siemens **SCL** (source externe TIA Portal), Schneider **PLCopen XML**, CSV générique, JSON natif. **Import L5X** pour reprendre un programme existant. La **version cible** (Studio 5000, TIA Portal, Machine Expert) et le modèle d'automate sont demandés à la création, modifiables dans l'en-tête, et reportés dans les exports et dans le contexte donné à l'IA.
- **Validation statique** : noms, doublons, types, arguments d'instructions, tags non déclarés, double-bobine, blocs ST non fermés. Les erreurs bloquent l'export.
- **Organisateur à gauche** : dossiers imbriqués, glisser-déposer, renommer, dupliquer, recherche.
- **100 % local** : base SQLite sur ton poste, aucune télémétrie. Mets une **clé API** (OpenAI, Anthropic, Gemini, OpenRouter…) ou utilise **Ollama** / LM Studio en local : rien ne quitte alors ton ordinateur.
- **Sauvegarde / restauration** : archive `.zip` cohérente, sauvegarde automatique quotidienne, sauvegarde de sécurité avant chaque restauration. Les clés API ne sont jamais incluses.
- Thème sombre/clair, interface en français.

| Logique + aperçu | Tags | Validation |
|---|---|---|
| ![](docs/screenshots/01-logique.png) | ![](docs/screenshots/02-tags.png) | ![](docs/screenshots/03-validation.png) |

| Assistant IA | Export |
|---|---|
| ![](docs/screenshots/05-assistant.png) | ![](docs/screenshots/04-export.png) |

| FBD | AOI |
|---|---|
| ![](docs/screenshots/08-fbd.png) | ![](docs/screenshots/09-aoi.png) |

| Analyse d'un programme | Devis |
|---|---|
| ![](docs/screenshots/10-analysis.png) | ![](docs/screenshots/11-quote.png) |

| Historique de versions | Import d'une liste d'E/S |
|---|---|
| ![](docs/screenshots/12-versions.png) | ![](docs/screenshots/13-io-import.png) |

**Demande structurée** : joins un devis ou un cahier des charges (PDF, DOCX, XLSX, TXT) et clique sur la baguette : AutoLogik transforme ta demande libre, les documents, l'automate/la version cible, la portée et le programme actuel en un **brief structuré** (objectif, plateforme, portée, programme actuel, documents, contraintes, livrable, points à confirmer), lisible et modifiable avant l'envoi, sans appel à l'IA.

**Références de format** : la structure exacte du fichier dépend de la version du logiciel du fabricant. Importe un petit **export réel de ta version** (L5X Studio 5000, PLCopen XML Machine Expert, source SCL TIA Portal) : AutoLogik l'analyse, reprend la révision, le schéma et les options d'export du L5X dans ses exports, te montre les **écarts** entre ce qu'il génère et ce que ton logiciel écrit, et donne le résumé à l'IA. Seule l'analyse est conservée, pas le fichier ; les écarts sont signalés (pas corrigés en silence) pour que tu les testes.

Pas satisfait de ce que l'IA a produit ? Tout reste modifiable à la main : éditeur de code, tags, paramètres d'AOI et, dans l'aperçu ladder, chaque échelon peut être déplacé, modifié (avec son commentaire), supprimé ou ajouté via les boutons de son en-tête.

![](docs/screenshots/16-manual-edit.png)

Simulateur de ladder :

![](docs/screenshots/14-simulator.png)

Scénarios de test (`set` / `wait` / `expect`) avec résultat par vérification et chronogramme :

![](docs/screenshots/15-scenario.png)

## Installation

### Windows (exe)

Choisis un fichier dans la [dernière release](https://github.com/Installation-04/AutoLogik/releases/latest) :

| Fichier | Pour | Remarques |
|---|---|---|
| `AutoLogik-Setup-x.y.z.exe` | Installateur | Raccourci du menu Démarrer et désinstallation. Installation pour ton utilisateur sans droits administrateur par défaut (ou pour tous les utilisateurs si tu le choisis). Tes programmes et réglages sont conservés à la désinstallation. |
| `AutoLogik-Portable-x.y.z.zip` | Portable | Décompresse où tu veux (clé USB incluse) et double-clique `AutoLogik.exe`. Les données vont dans un dossier `data` à côté de l'exe (grâce à `portable.txt`). |
| `AutoLogik.exe` | Exe seul | Ce que télécharge la mise à jour intégrée. Sans `portable.txt`, les données vont dans `%APPDATA%\AutoLogik`. |

Chaque fichier a son `.sha256`. L'app utilise WebView2 (inclus avec Windows 10/11 récents) et ressemble à un programme Windows 11 : barre de menus, barre de commandes, barre d'état, thème clair/sombre selon le système. Les fichiers ne sont pas signés : SmartScreen peut avertir au premier lancement. Une release est publiée automatiquement à chaque changement fusionné dans `main`.

**Mises à jour :** au démarrage, AutoLogik consulte la page publique des releases GitHub (rien de tes données n'est envoyé ; désactivable dans Réglages → À propos) et affiche une bannière si une version plus récente existe. Dans l'exe Windows, *Mettre à jour* télécharge le nouvel `AutoLogik.exe`, vérifie son SHA-256 avec le fichier `.sha256` de la release, sauvegarde tes données, puis redémarre sur la nouvelle version (l'ancien exe reste en `AutoLogik.exe.bak`). Ailleurs, un lien mène à la page de la release.

### Depuis les sources

```bash
pip install -r requirements.txt
cd frontend && npm ci && npm run build && cd ..
python -m uvicorn backend.main:app --port 8000     # puis http://localhost:8000
# ou la fenêtre de bureau :
pip install -r requirements-desktop.txt && python desktop.py
```

Construire l'exe (sous Windows) : `python build_exe.py` → `dist/AutoLogik.exe`.

Données : `%APPDATA%\AutoLogik` (Windows) ou `~/.local/share/autologik`, modifiable avec `AUTOLOGIK_DATA_DIR`.

## Fabricants et formats

| Fabricant | Logiciel | Export | Langages générés |
|---|---|---|---|
| Rockwell / Allen-Bradley | Studio 5000 | `.L5X` (programme ou AOI seule), CSV de tags | Ladder (RLL), FBD, ST, AOI |
| Siemens | TIA Portal | `.scl` (source externe, AOI → FB) | SCL (ladder et FBD convertis) |
| Schneider Electric | Machine Expert | PLCopen XML (TC6 v2.01) | ST, FBD natif, FB (ladder converti en ST) |

### Ce qui est validé… et ce qui ne l'est pas

Les formats sont écrits d'après la documentation publique ([Rockwell – Import/Export](https://www.rockwellautomation.com/en-ie/docs/studio-5000-logix-designer/38-00/contents-ditamap/studio-5000-logix-designer/import-and-export.html), [format CSV](https://www.rockwellautomation.com/en-id/docs/studio-5000-logix-designer/38-00/contents-ditamap/studio-5000-logix-designer/import-and-export/csv-record-format.html), [PLCopen TC6](https://www.plcopen.org/system/files/downloads/tc6_xml_v201_technical_doc.pdf), [import PLCopen dans Machine Expert](https://product-help.schneider-electric.com/Machine%20Expert/V2.2/en/SoMMenu/SoMMenu/D-SE-0083973.html)). **Aucun fichier généré n'a encore été importé dans les logiciels réels** (Studio 5000, TIA Portal et Machine Expert n'étaient pas disponibles pour les tests automatisés). Points à confirmer sur ton poste :

- L5X : structure `Program/Tags/Routines` ; l'import peut exiger une révision ≤ à celle de ton Studio 5000 (réglable).
- CSV Rockwell : l'en-tête exact varie selon la version.
- SCL et PLCopen : l'import dépend de la version du logiciel.

👉 Si un import échoue, ouvre une *issue* avec le message d'erreur et un export de référence (L5X / CSV) : le générateur sera aligné dessus.

Limites actuelles : le ladder n'est exporté nativement que pour Rockwell (Siemens/Schneider : converti en texte structuré, avec avertissements pour les instructions non convertibles, ex. `ONS`) ; le FBD natif existe pour Rockwell (blocs AND/OR/XOR/NOT/ADD/SUB/MUL/DIV/comparaisons/TON/TOF/CTU et AOI) et PLCopen ; l'import L5X ne relit pas le FBD ; tous les tags sont à portée programme, les types TIMER/COUNTER sont déclarés sans valeurs membres sauf préréglage.

## Fournisseurs d'IA

| Fournisseur | Notes |
|---|---|
| Ollama | local, `http://localhost:11434`, ex. `ollama pull qwen2.5-coder` |
| OpenAI / Gemini / OpenRouter | clé API, API compatible OpenAI |
| Anthropic | clé API, `/v1/messages` |
| Compatible OpenAI | LM Studio, vLLM, serveur maison |

L'IA produit une représentation intermédiaire (JSON : tags + routines) ; ce sont des exporteurs déterministes qui écrivent le XML/SCL, ce qui est bien plus fiable que de demander au modèle d'écrire du XML de fabricant. Une proposition invalide est corrigée automatiquement (jusqu'à 2 essais). La clé API est stockée dans la base locale (non chiffrée) et exclue des sauvegardes.

## Architecture

```
backend/   FastAPI + SQLAlchemy (SQLite WAL)
  plc/     IR, ladder, validation, exporteurs (rockwell, siemens, schneider)
  ai/      fournisseurs + génération (prompt, réparation)
frontend/  React + Vite + Tailwind (servi par l'API)
desktop.py lanceur de fenêtre ; build_exe.py → PyInstaller
```

Tests : `pip install -r requirements-dev.txt && python -m pytest` (voir [CONTRIBUTING.md](CONTRIBUTING.md)).

## Feuille de route

- Validation des formats avec de vrais exports (L5X, CSV, TIA, Machine Expert)
- Ladder natif pour Siemens (LAD) et Schneider (LD) ; import FBD
- Chiffrement de la clé API (DPAPI / trousseau Windows)
- Types de données utilisateur (UDT) et portée contrôleur

## Documentation et contribution

- [Formats et compatibilité](docs/compatibility.md) (en anglais) : ce qui est validé, ce qui ne l'est pas, limites connues.
- [CONTRIBUTING.md](CONTRIBUTING.md) : les rapports d'import échoué avec un export de référence sont les plus utiles.
- [SECURITY.md](SECURITY.md) : signalement d'une vulnérabilité.

## Licence

[GNU AGPL-3.0](LICENSE) (copyright 2026 AutoLogik contributors). Tu peux utiliser, étudier et modifier AutoLogik, mais toute copie ou version modifiée que tu distribues, ou que tu offres à des utilisateurs par le réseau, doit rester sous la même licence avec son code source complet. Les versions publiées avant ce changement (v3.0.0 à v3.1.x) l'ont été sous licence MIT et restent disponibles sous celle-ci pour ceux qui les ont reçues. AutoLogik ne remplace ni les logiciels des fabricants ni une validation de sécurité fonctionnelle ; aucune garantie.
