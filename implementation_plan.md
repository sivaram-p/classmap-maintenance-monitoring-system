# Implementation Plan – Clean Up Template Inline CSS

Move all internal/inline `<style>` blocks from 18 HTML template files into modular, sorted static CSS files inside the `accounts/static` directory. Unify repeating CSS declarations (e.g., buttons, action cards, panels, badges, themed inputs, and modals) to resolve code duplication, keeping styles fully separate from structure.

---

## Proposed Changes

We will create **4 new static CSS files** in `login_backend/accounts/static/` and modify `style.css` to centralize all template styles:
1. [MODIFY] `style.css` — Global design tokens, resets, navigation, card base, modals, and shared loader utilities.
2. [NEW] `dashboard.css` — Unified dashboard and reports UI (action panels, info tiles, tables, forms, badges, drawers, list items).
3. [NEW] `map_editor.css` — Standard canvas wrapper, dock, and control layout styles for the standalone Map Editor.
4. [NEW] `classroom_map.css` — Canvas viewer layout, tooltips, and legends for the 2D Classroom Map.
5. [NEW] `report_pdf.css` — Custom print-friendly layout styles for the Admin Report PDF.

---

## Detailed Component Plan

### 1. Central Static Styles (`accounts/static/`)

#### [MODIFY] [style.css](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/accounts/static/style.css)
- Append the global `.loading-spinner` utility styles used by the `login.html` and `signup.html` pages.
```css
/* ═══════════════════════════════════════════
   GLOBAL SHARED UTILITIES
   ═══════════════════════════════════════════ */
.loading-spinner.hidden { display: none; }
.loading-spinner { color: #666; text-align: center; margin: 10px 0; font-style: italic; }
```

#### [NEW] [dashboard.css](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/accounts/static/dashboard.css)
- Unify repeating dashboard rules from `base_dashboard.html`, `cr_dashboard.html`, `student_dashboard.html`, `maintenance_dashboard.html`, etc.
- **Card Sizing Helpers** to handle page-specific maximum widths nicely (preserving exact dimensions):
  ```css
  .card-width-680 { max-width: 680px !important; }
  .card-width-820 { max-width: 820px !important; }
  .card-width-900 { max-width: 900px !important; }
  .card-width-1150 { max-width: 1150px !important; }
  .card-width-1200 { max-width: 1200px !important; }
  ```
- **Shared Action Sections & Titles**:
  ```css
  .action-section, .maint-section { margin-bottom: 24px; padding: 24px; background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 18px; transition: border-color 0.2s ease; }
  .action-title, .maint-section-title { font-size: 11px; font-weight: 700; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 14px; padding-bottom: 10px; border-bottom: 1px solid rgba(255, 255, 255, 0.07); }
  .maint-section-title { color: #6366f1; }
  ```
- **Unified Action Buttons**: Standard glass, primary, and colored (accent/blue/danger/disabled) state styles.
- **Info Tiles & Stat Boxes**: Merge `.info-tiles` / `.info-tile` and `.stat-strip` / `.stat-box` styles.
- **Status Badges & Severities**: Standardized `.badge` and `.status-badge` classes with all color variables (`.b-pending`, `.status-accepted`, `.b-high`, etc.).
- **Themed Inputs & Selects**: `.themed-input` and `.themed-select` rules, including background drop-down arrows.
- **Modals / Dialog Overlays**: Overlays like `.del-overlay`, `.drawer-overlay`, slide-out `.detail-drawer`, and custom animations (`fadeInToast`, `pulseGlow`).

#### [NEW] [map_editor.css](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/accounts/static/map_editor.css)
- Centralize full-screen body overlay, background blobs, fixing the fixed `.navbar` / `.dock`, Fabric `.canvas` wraps, responsive dock alignments, and `.zoomDisplay` tags.

#### [NEW] [classroom_map.css](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/accounts/static/classroom_map.css)
- Contains viewer-specific styles for classroom_map including clickable asset coloring, canvas sizing wrapper, legends bar layout, and `#assetTooltip` boxes.

#### [NEW] [report_pdf.css](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/accounts/static/report_pdf.css)
- Centralize custom print layout styles for `admin_report_pdf.html`, print/pdf summary boxes, report score tags (`crit`/`high`/`med`/`low`), media queries for `@media print`, etc.

---

### 2. Django Templates Update

#### [MODIFY] [base_dashboard.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/dashboard/templates/base_dashboard.html)
- Load `dashboard.css` dynamically:
  ```html
  <link rel="stylesheet" href="{% static 'style.css' %}">
  <link rel="stylesheet" href="{% static 'dashboard.css' %}">
  ```
- Delete its custom style blocks (both compact avatar nav additions and toast animations).

#### [MODIFY] All Child Dashboards/Reports inheriting `base_dashboard`
Delete internal `<style>` blocks. Add the appropriate width helper classes to `.card` elements where custom widths were previously configured:
- [cr_dashboard.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/dashboard/templates/cr_dashboard.html) (add `.card-width-820` to `.card`)
- [student_dashboard.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/dashboard/templates/student_dashboard.html) (add `.card-width-820` to `.card`)
- [maintenance_dashboard.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/dashboard/templates/maintenance_dashboard.html) (add `.card-width-900` to `.card`)
- [cr_students.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/dashboard/templates/cr_students.html) (add `.card-width-900` to `.card`)
- [cr_management.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/dashboard/templates/cr_management.html) (uses default layout widths)
- [cr_section_detail.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/dashboard/templates/cr_section_detail.html) (uses default layout widths)
- [admin_reports.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/reports/templates/reports/admin_reports.html) (add `.card-width-1150` to `.card`)
- [cr_moderate.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/reports/templates/reports/cr_moderate.html) (uses default layout widths)
- [edit_report.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/reports/templates/reports/edit_report.html) (add `.card-width-680` to `.card`)
- [my_reports.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/reports/templates/reports/my_reports.html) (add `.card-width-820` to `.card`)
- [select_classroom.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/reports/templates/reports/select_classroom.html) (add `.card-width-820` to `.card`)
- [submit_report.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/reports/templates/reports/submit_report.html) (add `.card-width-680` to `.card`)

#### [MODIFY] Standalone / Custom Templates
- [login.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/accounts/templates/login.html) — Remove style block (spinner).
- [signup.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/accounts/templates/signup.html) — Remove style block (spinner).
- [map_editor.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/dashboard/templates/map_editor.html) — Add `{% load static %}` at the top, link `{% static 'map_editor.css' %}`, and delete style block.
- [classroom_map.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/reports/templates/reports/classroom_map.html) — Link `{% static 'classroom_map.css' %}` after style.css, and delete style block.
- [admin_report_pdf.html](file:///Users/sivaram.p/classmap-mm/S-10%20copy/login_backend/reports/templates/reports/admin_report_pdf.html) — Add `{% load static %}` at the top, link `{% static 'report_pdf.css' %}`, and delete style block.

---

## Verification Plan

### Automated Checks
- Run Django dev server to check that there are no backend template compilation or syntax errors.
- Inspect rendered pages in the browser to ensure CSS static assets load successfully with an HTTP 200 (no 404s).

### Manual UI Verification
- Log in as Student, CR, and Maintenance Admin.
- Inspect all dashboards and verification layouts. Compare page elements, card dimensions, button hovers, overlays, and color theme contrasts with original views to guarantee perfect visual fidelity (no visual errors or layout misalignments).
