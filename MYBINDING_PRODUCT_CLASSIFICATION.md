# MyBinding Product Classification: Supplies vs Equipment

## Overview

MyBinding products are automatically classified as **Supplies** (55% margin) or **Equipment** (30% margin) based on multiple signals from the product data.

---

## Classification Logic (Priority Order)

### **Signal 1: GMC Category** (Highest Priority)
If the product has a Google Merchant Center category, we check for category keywords:

**Equipment Categories:**
- Contains: `machine`, `equipment`, `device`, `tool`
- Example: "Office Machines", "Binding Equipment"

**Supplies Categories:**
- Contains: `supplies`, `consumable`, `material`, `paper`, `film`
- Example: "Office Supplies", "Laminating Materials"

---

### **Signal 2: Price Heuristic**
If product price is available, we use price as a signal (with keyword validation):

**Price ≥ $100:**
- Likely Equipment
- BUT: If product name contains supplies keywords (paper, film, pouch, etc.) → Supplies
- If product name contains equipment keywords (machine, binder, etc.) → Equipment

**Price < $100:**
- Likely Supplies
- BUT: If product name contains equipment keywords → Equipment

**Rationale:** Equipment (machines, binders, laminators) typically costs more than supplies (paper, film, binding coils).

---

### **Signal 3: Keyword Matching**
If category and price are not available, we use keyword matching in product name/title:

**Equipment Keywords** (checked first):
- `machine`, `binder`, `laminator`, `cutter`, `shredder`, `punch`
- `trimmer`, `folder`, `press`, `system`, `unit`, `device`, `equipment`
- `binding machine`, `laminating machine`, `punch machine`

**Supplies Keywords:**
- `binding`, `spine`, `cover`, `paper`, `film`, `pouch`, `sheet`
- `tape`, `label`, `sticker`, `ink`, `toner`, `cartridge`, `ribbon`
- `supplies`, `refill`, `replacement`
- `binding coil`, `binding wire`, `laminating pouch`, `laminating film`

---

### **Signal 4: Default**
If none of the above signals provide a clear classification:
- **Default: Supplies** (more common category based on Slack conversation data)

---

## Examples

### Equipment Examples:
- "Binding Machine" → Equipment (keyword: "machine")
- "Laminator Pro 300" → Equipment (keyword: "laminator")
- "Paper Cutter System" → Equipment (keyword: "cutter", "system")
- "$250 Binder" → Equipment (price ≥ $100, keyword: "binder")

### Supplies Examples:
- "Binding Coils" → Supplies (keyword: "binding", "coil")
- "Laminating Film" → Supplies (keyword: "film")
- "Paper Pouch" → Supplies (keyword: "paper", "pouch")
- "$45 Binding Wire" → Supplies (price < $100, keyword: "binding", "wire")

### Edge Cases:
- "$150 Paper Set" → Supplies (expensive but has "paper" keyword)
- "$80 Punch" → Equipment (price < $100 but has "punch" keyword)

---

## Margin Assignment

Once classified:
- **Supplies** → 55% margin (from Slack: 50-60% average)
- **Equipment** → 30% margin (from Slack)

---

## How It's Used

1. **During Analysis:** When a MyBinding product doesn't have an explicit margin in the CSV, the classification function runs automatically
2. **Multiple Signals:** Uses GMC category, price, and keywords for accurate classification
3. **Fallback:** If all signals fail, defaults to Supplies (more common)

---

## Improving Classification

To improve accuracy, you can:
1. **Add more keywords** to the keyword lists
2. **Adjust price threshold** (currently $100)
3. **Add GMC category mappings** for specific categories
4. **Create manual mapping CSV** for products that are hard to classify automatically

---

**Last Updated:** 2026-01-21
