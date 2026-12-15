<div align="center">

# AutoLogik

**Programmation d'automates (PLC) assistée par IA — local, simple, exportable.**

Décris la séquence en français, l'IA propose les tags et la logique, tu valides l'aperçu ladder, tu exportes vers **Studio 5000**, **TIA Portal** ou **Machine Expert**.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-local-003B57?logo=sqlite&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-.exe-0078D6?logo=windows&logoColor=white)

![Aperçu ladder](docs/screenshots/06-apercu-ia.png)

</div>

> ⚠️ **Sécurité** : le code généré par IA doit toujours être relu, simulé et testé par une personne qualifiée avant toute mise en service. AutoLogik ne remplace ni les logiciels des fabricants, ni la validation de sécurité fonctionnelle.

## Fonctionnalités

- **Assistant IA** : décris la machine, reçois une proposition (tags + routines). Rien n'est écrit avant que tu cliques *Appliquer* — et c'est annulable.
- **Aperçu ladder** en direct avant l'export, avec éditeur de code coloré (RLL en texte « Logix », ST).
- **Liste des tags** éditable (type, E/S, adresse, valeur initiale, description) et **export CSV**.
- **Export** : Rockwell **L5X** (import Studio 5000) + CSV de tags, Siemens **SCL** (source externe TIA Portal), Schneider **PLCopen XML**, CSV générique, JSON natif. **Import L5X** pour reprendre un programme existant.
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

## Installation

### Windows (exe)

Télécharge `AutoLogik.exe` dans les [Releases](../../releases) (ou l'artefact du workflow *Build Windows*) et double-clique. Utilise WebView2 (inclus avec Windows 10/11 récents).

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
| Rockwell / Allen-Bradley | Studio 5000 | `.L5X` (programme), CSV de tags | Ladder (RLL), ST |
| Siemens | TIA Portal | `.scl` (source externe) | SCL |
| Schneider Electric | Machine Expert | PLCopen XML (TC6 v2.01) | ST |

### Ce qui est validé… et ce qui ne l'est pas

Les formats sont écrits d'après la documentation publique ([Rockwell – Import/Export](https://www.rockwellautomation.com/en-ie/docs/studio-5000-logix-designer/38-00/contents-ditamap/studio-5000-logix-designer/import-and-export.html), [format CSV](https://www.rockwellautomation.com/en-id/docs/studio-5000-logix-designer/38-00/contents-ditamap/studio-5000-logix-designer/import-and-export/csv-record-format.html), [PLCopen TC6](https://www.plcopen.org/system/files/downloads/tc6_xml_v201_technical_doc.pdf), [import PLCopen dans Machine Expert](https://product-help.schneider-electric.com/Machine%20Expert/V2.2/en/SoMMenu/SoMMenu/D-SE-0083973.html)). **Aucun fichier généré n'a encore été importé dans les logiciels réels** (Studio 5000, TIA Portal et Machine Expert n'étaient pas disponibles pour les tests automatisés). Points à confirmer sur ton poste :

- L5X : structure `Program/Tags/Routines` ; l'import peut exiger une révision ≤ à celle de ton Studio 5000 (réglable).
- CSV Rockwell : l'en-tête exact varie selon la version.
- SCL et PLCopen : l'import dépend de la version du logiciel.

👉 Si un import échoue, ouvre une *issue* avec le message d'erreur et un export de référence (L5X / CSV) : le générateur sera aligné dessus.

Limites actuelles : le ladder n'est généré que pour Rockwell (Siemens/Schneider : texte structuré), tous les tags sont à portée programme, les types TIMER/COUNTER sont déclarés sans valeurs membres sauf préréglage.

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

Tests : `pip install -r requirements-dev.txt && python -m pytest` (28 tests).

## Feuille de route

- Validation des formats avec de vrais exports (L5X, CSV, TIA, Machine Expert)
- Ladder pour Siemens (LAD) et Schneider
- Chiffrement de la clé API (DPAPI / trousseau Windows)
- Types de données utilisateur (UDT) et portée contrôleur
