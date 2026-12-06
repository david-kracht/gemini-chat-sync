# ruff: noqa: F821, E402
"""Inkrementeller Backward-Delta-Sync fuer Google Gemini Web-Chats.

Unterstuetzt:
- Fine-grained Modes: `overview` (nur Sidebar-Index), `sync` (Backward-Delta), `full` (Voll-Export)
- Selektive Chat-Filterung (`cids`), optionale Toggles (`export_canvas`, `export_attachments`)
- Sichere bidirektionale Loeschung aus sessions.md (`Löschen: [x]` -> Dry-Run default, `--apply-deletes`)
- Sauberen HTML-Demo-Export via Exportieren -> Code herunterladen (mit Fallback ohne Bard-Skripte)
- Export von Text-/Code-Anhaengen & generierten/eingebetteten Bildern nach `attachments/`
- Atomare Dateischreibvorgaenge, 1x Retry bei Fehlern & automatischen `sessions.md`-Rebuild

Steuerung ueber Umgebungsvariable `GEMINI_SYNC_CONFIG_JSON` (gesetzt von `cli.py`).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

# --- Config (Dual-Use: voll parametrisierbar ueber GEMINI_SYNC_CONFIG_JSON) ---
_DEFAULT_CFG = {
	'out_dir': str(Path.cwd()),
	'mode': 'sync',  # 'overview' | 'sync' | 'full'
	'cids': [],
	'export_canvas': True,
	'export_attachments': True,
	'dry_run': False,
	'apply_deletes': False,
	'purge_local': False,
	'marked_deletes': [],
	'lang': 'en',
	'pkg_src_dir': '',
}
CFG = dict(_DEFAULT_CFG)
if os.environ.get('GEMINI_SYNC_CONFIG_JSON'):
	CFG.update(json.loads(os.environ['GEMINI_SYNC_CONFIG_JSON']))

BASE = Path(CFG['out_dir']).resolve()
CHATS_DIR = BASE / 'chats'
STATE_PATH = BASE / 'sync_state.json'
_pkg_src = CFG.get('pkg_src_dir')
if _pkg_src and _pkg_src not in sys.path:
	sys.path.insert(0, _pkg_src)

from gemini_chat_sync.i18n import normalize_lang
from gemini_chat_sync.i18n import t as tr
from gemini_chat_sync.sessions import atomic_write_json, atomic_write_text, parse_marked_deletions, rebuild_sessions

LANG = normalize_lang(CFG.get('lang'))

CHATS_DIR.mkdir(parents=True, exist_ok=True)


HTML_TO_MD_JS = r"""
function htmlToMd(root) {
  if (!root) return '';
  function walk(node, inPre = false) {
    if (node.nodeType === 3) {
      return inPre ? node.nodeValue : node.nodeValue.replace(/\s+/g, ' ');
    }
    if (node.nodeType !== 1) return '';
    const tag = node.tagName.toLowerCase();
    if (tag === 'button' || tag === 'mat-icon' || node.classList.contains('cdk-visually-hidden')) return '';
    if (tag === 'immersive-entry-chip') {
      const lines = (node.innerText || '').split('\n').map(s => s.trim()).filter(Boolean);
      const title = lines[0] || 'Canvas';
      if (typeof window.__buCanvasMap === 'object' && window.__buCanvasMap[title]) {
        return '\n\n> 📄 **Canvas:** [`' + title + '`](./' + window.__buCanvasMap[title] + ')\n\n';
      }
      return '\n\n> 📄 **Canvas:** `' + title + '`\n\n';
    }
    if (node.classList.contains('katex')) {
      const ann = node.querySelector('annotation[encoding="application/x-tex"]');
      if (ann && ann.textContent) {
        const tex = ann.textContent.trim();
        return node.classList.contains('katex-display') ? '\n$$' + tex + '$$\n' : '$' + tex + '$';
      }
    }
    if (tag === 'br') return '\n';
    if (tag === 'hr') return '\n---\n\n';
    if (tag === 'pre') {
      const codeEl = node.querySelector('code');
      let lang = '';
      if (codeEl && codeEl.className) {
        const m = codeEl.className.match(/language-([a-zA-Z0-9_+-]+)/);
        if (m) lang = m[1];
      }
      const txt = (codeEl ? codeEl.innerText : node.innerText) || '';
      return '\n```' + lang + '\n' + txt.replace(/\n$/, '') + '\n```\n\n';
    }
    if (tag === 'code' && !inPre) {
      return '`' + (node.innerText || '').replace(/`/g, '\\`') + '`';
    }
    const children = Array.from(node.childNodes).map(c => walk(c, inPre)).join('');
    if (/^h[1-6]$/.test(tag)) {
      const lvl = '#'.repeat(parseInt(tag[1], 10));
      return '\n' + lvl + ' ' + children.trim() + '\n\n';
    }
    if (tag === 'p') return children.trim() ? children.trim() + '\n\n' : '';
    if (tag === 'strong' || tag === 'b') return children.trim() ? '**' + children.trim() + '**' : '';
    if (tag === 'em' || tag === 'i') return children.trim() ? '*' + children.trim() + '*' : '';
    if (tag === 'a') {
      const href = node.getAttribute('href') || '';
      return href ? '[' + (children.trim() || href) + '](' + href + ')' : children;
    }
    if (tag === 'blockquote') {
      return children.trim().split('\n').map(l => '> ' + l).join('\n') + '\n\n';
    }
    if (tag === 'li') {
      const parentTag = node.parentElement ? node.parentElement.tagName.toLowerCase() : 'ul';
      const prefix = parentTag === 'ol' ? '1. ' : '- ';
      return prefix + children.trim().replace(/\n+/g, '\n  ') + '\n';
    }
    if (tag === 'ul' || tag === 'ol') return '\n' + children + '\n';
    if (tag === 'table') {
      const rows = Array.from(node.querySelectorAll('tr')).map(tr =>
        Array.from(tr.querySelectorAll('th, td')).map(td => (td.innerText || '').trim().replace(/\s+/g, ' ').replace(/\|/g, '\\|'))
      ).filter(r => r.length > 0);
      if (!rows.length) return '';
      const hdr = '| ' + rows[0].join(' | ') + ' |';
      const sep = '| ' + rows[0].map(() => '---').join(' | ') + ' |';
      const body = rows.slice(1).map(r => '| ' + r.join(' | ') + ' |').join('\n');
      return '\n' + [hdr, sep, body].filter(Boolean).join('\n') + '\n\n';
    }
    return children;
  }
  return walk(root).replace(/\n{3,}/g, '\n\n').trim();
}
"""


def slugify(text: str, max_len: int = 50) -> str:
	s = text.lower()
	for a, b in [('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue'), ('ß', 'ss')]:
		s = s.replace(a, b)
	s = re.sub(r'[^a-z0-9]+', '_', s).strip('_')
	return (s[:max_len].strip('_')) or 'item'


def sanitize_filename(name: str, fallback: str = 'attachment.txt') -> str:
	name = Path(name.strip()).name
	name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .')
	return name or fallback


def turn_hash(user_txt: str, model_txt: str) -> str:
	payload = f'{user_txt.strip()[:400]}||{model_txt.strip()[:400]}'
	return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]


def canvas_fingerprint(chips: list[str]) -> str:
	if not chips:
		return ''
	payload = '||'.join(c.strip() for c in chips if c.strip())
	return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]


def close_immersive_panels() -> None:
	js(r"""(() => {
	  const sels = [
	    'immersive-panel button[aria-label*="Schließen" i]',
	    'immersive-panel button[aria-label*="Close" i]',
	    'response-element button[aria-label*="Schließen" i]',
	    'response-element button[aria-label*="Close" i]',
	    'inline-preview button[aria-label*="Schließen" i]',
	    'inline-preview button[aria-label*="Close" i]',
	    'code-immersive button[aria-label*="Schließen" i]',
	    'code-immersive button[aria-label*="Close" i]',
	    'immersive-panel [data-test-id="close-button"]',
	    'response-element [data-test-id="close-button"]'
	  ];
	  for (const sel of sels) {
	    const b = document.querySelector(sel);
	    if (b) { b.click(); break; }
	  }
	})()""")


def ensure_sidebar_open() -> None:
	js(r"""(() => {
	  const openBtn = document.querySelector(
	    'button[aria-label*="Seitenleiste öffnen" i], button[aria-label*="Open sidebar" i], button[aria-label*="Expand menu" i], button[aria-label*="Menü maximieren" i]'
	  );
	  if (openBtn) {
	    openBtn.click();
	    return;
	  }
	  const conv = document.querySelector('[data-test-id="conversation"]');
	  if (conv && (conv.innerText || '').trim().length > 0) return;
	  const toggle = document.querySelector('button[data-test-id="side-nav-menu-button"], button[aria-label*="Hauptmenü" i], button[aria-label*="Main menu" i]');
	  if (toggle) toggle.click();
	})()""")
	for _ in range(15):
		time.sleep(0.25)
		ready = js(r"""(() => {
		  const convs = Array.from(document.querySelectorAll('[data-test-id="conversation"]'));
		  return convs.some(el => (el.innerText || '').trim().length > 0);
		})()""")
		if ready:
			break


def load_sidebar() -> list[dict]:
	ensure_sidebar_open()
	prev, stable = 0, 0
	for _ in range(45):
		cnt = js(r"""(() => {
		  const scroller = document.querySelector('bard-sidenav infinite-scroller') || Array.from(document.querySelectorAll('infinite-scroller')).find(s => s.querySelector('[data-test-id="conversation"]'));
		  if (scroller) {
		    scroller.scrollTop = scroller.scrollHeight;
		    scroller.dispatchEvent(new Event('scroll'));
		  }
		  return document.querySelectorAll('[data-test-id="conversation"]').length;
		})()""")
		if cnt == prev:
			stable += 1
			if stable >= 4:
				break
		else:
			stable = 0
		prev = cnt
		time.sleep(0.35)

	items = js(r"""(() => {
	  return Array.from(document.querySelectorAll('[data-test-id="conversation"]')).map((el, idx) => {
	    const a = el.querySelector('a[href*="/app/"], a[href*="/gem/"]');
	    const href = a ? a.getAttribute('href') : '';
	    const cid = (el.getAttribute('data-conversation-id') || '').replace(/^c_/, '') || (href.split('?')[0].split('/').pop());
	    const icons = Array.from(el.querySelectorAll('mat-icon, [fonticon], [data-mat-icon-name]')).map(ic => (ic.getAttribute('fonticon') || ic.getAttribute('data-mat-icon-name') || ''));
	    const pinned = icons.some(s => /keep|pin/i.test(s));
	    return {
	      sidebar_index: idx + 1,
	      cid,
	      title: (el.innerText || '').trim().replace(/\s+/g, ' '),
	      href,
	      pinned
	    };
	  });
	})()""")
	assert items and any(x.get('title') for x in items), (
		'Sidebar-Titel sind leer (Seitenleiste eingeklappt oder nicht geladen) — breche ab!'
	)
	return items


def open_chat(cid: str, href: str) -> None:
	"""Open a chat via hard navigation in the same tab to guarantee zero Angular SPA DOM bleed."""
	close_immersive_panels()
	already_loaded = js(f"""(() => {{
	  if (!location.href.includes("{cid}")) return false;
	  const cw = document.querySelector('chat-window');
	  return Boolean(cw && cw.querySelector('user-query, model-response') && !cw.querySelector('mat-spinner, mat-progress-bar'));
	}})()""")
	if already_loaded:
		return

	target_url = f'https://gemini.google.com{href}' if href.startswith('/') else f'https://gemini.google.com/app/{cid}'
	cdp('Page.navigate', url=target_url)
	time.sleep(1.6)

	deadline = time.time() + 14.0
	loaded = False
	while time.time() < deadline:
		try:
			ok = js(f"""(() => {{
			  if (document.readyState !== 'complete') return false;
			  if (!location.href.includes("{cid}")) return false;
			  const cw = document.querySelector('chat-window');
			  if (!cw) return false;
			  const hasTurn = Boolean(cw.querySelector('user-query, model-response'));
			  const spin = cw.querySelector('mat-spinner, mat-progress-bar');
			  return hasTurn && !spin;
			}})()""")
			if ok:
				loaded = True
				break
		except Exception:
			pass
		time.sleep(0.25)
	if not loaded:
		raise TimeoutError(f'Chat {cid} did not finish loading within 14s')
	time.sleep(0.4)


def scroll_up_nudge() -> tuple[int, bool]:
	"""Trigger Angular infinite-scroller upward lazy-load; returns (user_query_count, at_top)."""
	res = js(r"""(() => {
	  const scroller = document.querySelector('chat-window infinite-scroller.chat-history');
	  if (scroller) {
	    scroller.scrollTop = 200;
	    scroller.scrollTop = 0;
	    scroller.dispatchEvent(new Event('scroll'));
	  }
	  const cnt = document.querySelectorAll('chat-window user-query').length;
	  const atTop = !scroller || scroller.scrollTop <= 0;
	  return [cnt, atTop];
	})()""")
	return int(res[0]), bool(res[1])


def extract_visible_turns() -> dict:
	return js(
		'(() => {\n'
		+ HTML_TO_MD_JS
		+ r"""
	  const cw = document.querySelector('chat-window') || document;
	  const turns = [];
	  const uqs = Array.from(cw.querySelectorAll('user-query'));
	  const mrs = Array.from(cw.querySelectorAll('model-response'));
	  const count = Math.max(uqs.length, mrs.length);
	  for (let i = 0; i < count; i++) {
	    let userText = '', files = [], userImgSrcs = [];
	    if (uqs[i]) {
	      const clone = uqs[i].cloneNode(true);
	      clone.querySelectorAll('.cdk-visually-hidden, user-query-file-carousel, .new-file-preview-container, button').forEach(n => n.remove());
	      userText = (clone.innerText || '').trim();
	      files = Array.from(uqs[i].querySelectorAll('button.new-file-preview-file')).map(b => (b.getAttribute('aria-label') || b.innerText || '').trim()).filter(Boolean);
	      files = [...new Set(files)];
	      userImgSrcs = Array.from(uqs[i].querySelectorAll('img:not(.user-icon):not(.luminous-file-icon):not(.mavatar-image)'))
	        .filter(im => (im.naturalWidth || 0) >= 64 && im.src)
	        .map(im => im.src);
	    }
	    let modelMd = '', canvasChips = [], canvasMeta = [], modelImgSrcs = [];
	    if (mrs[i]) {
	      const contentEl = mrs[i].querySelector('message-content, .model-response-text') || mrs[i];
	      modelMd = htmlToMd(contentEl);
	      Array.from(mrs[i].querySelectorAll('immersive-entry-chip')).forEach(ch => {
	        const lines = (ch.innerText || '').split('\n').map(s => s.trim()).filter(Boolean);
	        const title = lines[0] || '';
	        if (title) {
	          canvasChips.push(title);
	          canvasMeta.push(lines.slice(0, 2).join(' | '));
	        }
	      });
	      modelImgSrcs = Array.from(mrs[i].querySelectorAll('img:not(.user-icon):not(.luminous-file-icon):not(.mavatar-image)'))
	        .filter(im => (im.naturalWidth || 0) >= 64 && im.src && !im.src.startsWith('data:image/svg'))
	        .map(im => im.src);
	    }
	    turns.push({ dom_idx: i, userText, files, userImgSrcs, modelMd, canvasChips, canvasMeta, modelImgSrcs });
	  }
	  const allChips = Array.from(cw.querySelectorAll('immersive-entry-chip'));
	  const latestMap = new Map();
	  allChips.forEach((ch, idx) => {
	    const lines = (ch.innerText || '').split('\n').map(s => s.trim()).filter(Boolean);
	    const title = lines[0] || '';
	    if (title) latestMap.set(title, idx);
	  });
	  return {
	    url: location.href.split('?')[0],
	    turns,
	    canvases: Array.from(latestMap.entries()).map(([title, chipIdx]) => ({ title, chipIdx }))
	  };
	})()"""
	)


def peek_last_turn_state() -> tuple[str, str]:
	"""Return (last_turn_hash, last_canvas_fingerprint) without scrolling up."""
	triple = js(
		'(() => {\n'
		+ HTML_TO_MD_JS
		+ r"""
	  const cw = document.querySelector('chat-window') || document;
	  const uqs = cw.querySelectorAll('user-query');
	  const mrs = cw.querySelectorAll('model-response');
	  let u = '', m = '', chips = [];
	  if (uqs.length) {
	    const cl = uqs[uqs.length - 1].cloneNode(true);
	    cl.querySelectorAll('.cdk-visually-hidden, user-query-file-carousel, .new-file-preview-container, button').forEach(n => n.remove());
	    u = (cl.innerText || '').trim();
	  }
	  if (mrs.length) {
	    const lastMr = mrs[mrs.length - 1];
	    const ce = lastMr.querySelector('message-content, .model-response-text') || lastMr;
	    m = htmlToMd(ce);
	    chips = Array.from(lastMr.querySelectorAll('immersive-entry-chip')).map(ch =>
	      (ch.innerText || '').split('\n').map(s => s.trim()).filter(Boolean).slice(0, 2).join(' | ')
	    ).filter(Boolean);
	  }
	  return [u, m, chips];
	})()"""
	)
	return turn_hash(triple[0], triple[1]), canvas_fingerprint(triple[2])


def export_canvases(
	chat_dir: Path, canvases: list[dict], only_titles: set[str] | None = None
) -> tuple[list[str], dict[str, str]]:
	"""Export latest version of canvases. Returns (list of rel paths, map title -> rel path)."""
	if not canvases or not CFG.get('export_canvas', True):
		return [], {}
	cdir = chat_dir / 'canvas'
	cdir.mkdir(exist_ok=True)
	exported: list[str] = []
	title_map: dict[str, str] = {}
	used = {p.name for p in cdir.glob('*')}

	for cv in canvases:
		c_title = cv['title']
		if only_titles is not None and c_title not in only_titles:
			continue
		c_idx = cv['chipIdx']
		close_immersive_panels()
		time.sleep(0.2)
		before_scf_ids = {
			t.get('targetId')
			for t in (cdp('Target.getTargets').get('targetInfos') or [])
			if 'scf.usercontent.goog' in (t.get('url') or '')
		}

		clicked_chip = js(f"""(() => {{
		  const chips = Array.from((document.querySelector('chat-window') || document).querySelectorAll('immersive-entry-chip'));
		  const chip = chips[{c_idx}];
		  if (!chip) return false;
		  const btn = Array.from(chip.querySelectorAll('button')).find(b => /vorschau|preview|öffnen|open/i.test(b.innerText || '')) || chip.querySelector('button') || chip;
		  btn.scrollIntoView({{block: 'center'}});
		  btn.click();
		  return true;
		}})()""")
		c_res: dict = {'ok': False}
		if clicked_chip:
			for _ in range(24):
				time.sleep(0.25)
				try:
					has_web_preview = js("Boolean(document.querySelector('web-preview'))")
					targets = cdp('Target.getTargets').get('targetInfos', [])
					scf = [
						t
						for t in targets
						if 'scf.usercontent.goog' in (t.get('url') or '') and t.get('targetId') not in before_scf_ids
					]
					if has_web_preview or scf:
						# Bevorzugt Original-HTML ueber Exportieren -> Code herunterladen (nur im echten Preview-Container!)
						clicked_exp = False
						for _ew in range(12):
							clicked_exp = js(r"""(() => {
							  const pv = document.querySelector('web-preview, inline-preview');
							  if (!pv) return false;
							  const re = pv.closest('response-element') || pv.parentElement;
							  if (!re) return false;
							  window.__buDownloadedBlobText = null;
							  if (!window.__buUrlHooked) {
							    window.__buUrlHooked = true;
							    const origCreate = URL.createObjectURL.bind(URL);
							    URL.createObjectURL = function(obj) {
							      if (obj && typeof obj.text === 'function') {
							        obj.text().then(t => { window.__buDownloadedBlobText = t; }).catch(() => {});
							      }
							      return origCreate(obj);
							    };
							  }
							  const expBtn = Array.from(re.querySelectorAll('button')).find(b => /\b(exportieren|export)\b/i.test((b.innerText || b.getAttribute('aria-label') || '').trim()));
							  if (expBtn) { expBtn.click(); return true; }
							  return false;
							})()""")
							if clicked_exp:
								break
							time.sleep(0.25)
						if clicked_exp:
							for _mw in range(8):
								time.sleep(0.2)
								clicked_dl = js(r"""(() => {
								  const items = Array.from(document.querySelectorAll('.mat-mdc-menu-content button, [role="menuitem"]'));
								  const dl = items.find(b => /code herunterladen|download code/i.test(b.innerText || ''));
								  if (dl) { dl.click(); return true; }
								  return false;
								})()""")
								if clicked_dl:
									break
							for _dl in range(12):
								time.sleep(0.2)
								dl_html = js('window.__buDownloadedBlobText')
								if dl_html and len(dl_html.strip()) > 50:
									c_res = {'ok': True, 'kind': 'html', 'content': dl_html}
									break
						if c_res.get('ok'):
							break

						# Fallback: neues Iframe-DOM dieses Tabs minus injizierte Bard-Skripte
						if scf:
							tid = scf[-1]['targetId']
							sid = cdp('Target.attachToTarget', targetId=tid, flatten=True)['sessionId']
							try:
								ev = cdp(
									'Runtime.evaluate',
									session_id=sid,
									expression="""(() => {
									  const cl = document.cloneNode(true);
									  cl.querySelectorAll('[data-bard-client-injected="true"]').forEach(e => e.remove());
									  return cl.documentElement ? cl.documentElement.outerHTML : '';
									})()""",
									returnByValue=True,
								)
							finally:
								cdp('Target.detachFromTarget', sessionId=sid)
							html = (ev.get('result') or {}).get('value') or ''
							if len(html.strip()) > 50:
								c_res = {'ok': True, 'kind': 'html', 'content': '<!DOCTYPE html>\n' + html}
								break
				except Exception:
					pass

				c_res = js(
					'(() => {\n'
					+ HTML_TO_MD_JS
					+ r"""
				  const ed = document.querySelector('immersive-editor .ProseMirror, immersive-editor .cm-content, code-immersive .cm-content, immersive-editor pre');
				  if (ed && (ed.innerText || '').trim().length > 0) {
				    if (ed.classList.contains('cm-content') || ed.tagName === 'PRE') {
				      return {ok: true, kind: 'code', content: ed.innerText || ''};
				    }
				    return {ok: true, kind: 'md', content: htmlToMd(ed)};
				  }
				  // Support fuer inline-preview (ohne .ProseMirror)
				  const ip = document.querySelector('inline-preview .markdown, inline-preview message-content, inline-preview [contenteditable]');
				  if (ip && (ip.innerText || '').trim().length > 20) {
				    return {ok: true, kind: 'md', content: htmlToMd(ip)};
				  }
				  return {ok: false};
				})()"""
				)
				if c_res.get('ok'):
					break
			close_immersive_panels()
			time.sleep(0.2)

		if c_res.get('ok') and c_res.get('content'):
			ext = '.html' if c_res.get('kind') == 'html' else ('.txt' if c_res.get('kind') == 'code' else '.md')
			fname = f'{slugify(c_title, 50)}{ext}'
			n = 2
			while fname in used and not (cdir / fname).exists():
				fname = f'{slugify(c_title, 46)}_{n}{ext}'
				n += 1
			used.add(fname)
			atomic_write_text(cdir / fname, c_res['content'].rstrip() + '\n')
			rel = f'canvas/{fname}'
			exported.append(rel)
			title_map[c_title] = rel
	return exported, title_map


def export_attachments(chat_dir: Path, turns: list[dict], start_num: int = 1) -> tuple[list[str], dict[int, list[str]]]:
	"""Export uploaded text/code files and embedded/generated images into attachments/.

	Returns (list of relative paths, map turn_offset -> list of markdown attachment lines).
	"""
	if not CFG.get('export_attachments', True):
		return [], {}
	adir = chat_dir / 'attachments'
	exported: list[str] = []
	turn_links: dict[int, list[str]] = {}
	seen_files: set[str] = set()

	# 1. Text/Code File Uploads ueber button.new-file-preview-file
	all_file_names = []
	for t in turns:
		for fn in t.get('files') or []:
			if fn not in seen_files:
				seen_files.add(fn)
				all_file_names.append(fn)

	for fn in all_file_names:
		safe_name = sanitize_filename(fn)
		target_path = adir / safe_name
		if target_path.exists() and target_path.stat().st_size > 0:
			exported.append(f'attachments/{safe_name}')
			continue

		close_immersive_panels()
		time.sleep(0.2)
		clicked = js(f"""(() => {{
		  const btns = Array.from(document.querySelectorAll('chat-window button.new-file-preview-file'));
		  const b = btns.find(x => (x.getAttribute('aria-label') || x.innerText || '').trim() === {json.dumps(fn)});
		  if (!b) return false;
		  b.scrollIntoView({{block: 'center'}});
		  b.click();
		  return true;
		}})()""")
		if clicked:
			content = ''
			for _ in range(18):
				time.sleep(0.25)
				content = (
					js(f"""(() => {{
				  const v = document.querySelector('immersive-sources-files-viewer, immersive-panel');
				  if (!v) return '';
				  const dcs = Array.from(v.querySelectorAll('.drive-viewer-text-content'));
				  const metaDivs = Array.from(v.querySelectorAll('div')).filter(x => x.children.length === 0 && (x.textContent || '').trim().startsWith('{{"id":'));
				  if (dcs.length && metaDivs.length === dcs.length) {{
				    for (let i = 0; i < metaDivs.length; i++) {{
				      try {{
				        const m = JSON.parse(metaDivs[i].textContent.trim());
				        if (m && m.title === {json.dumps(fn)}) {{
				          const txt = Array.from(dcs[i].querySelectorAll('pre.drive-viewer-text-page')).map(p => p.innerText || '').join('\\n');
				          if (txt.trim().length > 0) return txt;
				        }}
				      }} catch(e) {{}}
				    }}
				  }}
				  if (dcs.length === 1) {{
				    const txt = Array.from(dcs[0].querySelectorAll('pre.drive-viewer-text-page')).map(p => p.innerText || '').join('\\n');
				    if (txt.trim().length > 0) return txt;
				  }}
				  const fallback = v.querySelector('pre, code, .cm-content');
				  return fallback ? (fallback.innerText || '') : '';
				}})()""")
					or ''
				)
				if content.strip():
					break
			close_immersive_panels()
			time.sleep(0.2)
			if content.strip():
				adir.mkdir(exist_ok=True)
				atomic_write_text(target_path, content.rstrip() + '\n')
				exported.append(f'attachments/{safe_name}')

	# 2. Bilder (User-Uploads & Gemini-generierte Bilder) via Browser-Fetch
	for offset, t in enumerate(turns):
		turn_num = start_num + offset
		img_entries = [('user', src) for src in (t.get('userImgSrcs') or [])] + [
			('gemini', src) for src in (t.get('modelImgSrcs') or [])
		]
		for idx, (role, src) in enumerate(img_entries, 1):
			try:
				fetched = js(f"""(async () => {{
				  try {{
				    const r = await fetch({json.dumps(src)}, {{credentials: 'include'}});
				    if (!r.ok) return null;
				    const ct = r.headers.get('content-type') || 'image/png';
				    const buf = await r.arrayBuffer();
				    if (buf.byteLength < 256) return null;
				    let bin = '';
				    const bytes = new Uint8Array(buf);
				    for (let i = 0; i < bytes.length; i += 8192) {{
				      bin += String.fromCharCode(...bytes.subarray(i, i + 8192));
				    }}
				    return {{ ct, b64: btoa(bin) }};
				  }} catch (e) {{
				    return null;
				  }}
				}})()""")
				if not fetched or not fetched.get('b64'):
					continue
				ct = (fetched.get('ct') or 'image/png').lower()
				ext = (
					'.jpg'
					if ('jpeg' in ct or 'jpg' in ct)
					else ('.webp' if 'webp' in ct else ('.gif' if 'gif' in ct else '.png'))
				)
				raw = base64.b64decode(fetched['b64'])
				digest = hashlib.sha256(raw).hexdigest()[:8]
				fname = f'turn{turn_num}_{role}_{idx}_{digest}{ext}'
				adir.mkdir(exist_ok=True)
				target_img = adir / fname
				if not target_img.exists():
					tmp = target_img.with_name(f'.{target_img.name}.{os.getpid()}.tmp')
					tmp.write_bytes(raw)
					os.replace(tmp, target_img)
				rel = f'attachments/{fname}'
				exported.append(rel)
				turn_links.setdefault(offset, []).append(f'![{role}-image](./{rel})')
			except Exception:
				continue

	return sorted(set(exported)), turn_links


def inject_inline_canvas_links(model_md: str, title_map: dict[str, str]) -> str:
	if not title_map or not model_md:
		return model_md
	out = model_md
	for title, rel in title_map.items():
		plain = f'> 📄 **Canvas:** `{title}`'
		linked = f'> 📄 **Canvas:** [`{title}`](./{rel})'
		out = out.replace(plain, linked)
	return out


def format_turns_md(turns: list[dict], start_num: int, title_map: dict[str, str], img_links: dict[int, list[str]]) -> list[str]:
	out: list[str] = []
	for offset, t_item in enumerate(turns):
		num = start_num + offset
		user_txt = t_item.get('userText') or tr('chat.no_text', LANG)
		files = t_item.get('files') or []
		if files:
			file_links = ', '.join(
				f'[`{sanitize_filename(f)}`](./attachments/{sanitize_filename(f).replace(" ", "%20")})' for f in files
			)
			user_txt += '\n\n' + tr('chat.attachments_line', LANG, files=file_links)
		model_md = inject_inline_canvas_links(t_item.get('modelMd') or tr('chat.no_response', LANG), title_map)
		if offset in img_links:
			model_md += '\n\n' + '\n'.join(img_links[offset])
		out.extend(
			[
				f'## Turn {num}',
				'',
				'### 👤 User',
				user_txt,
				'',
				'### 🤖 Gemini',
				model_md,
				'',
				'---',
				'',
			]
		)
	return out


def update_chat_md_turns_header(md_text: str, total_turns: int) -> str:
	return re.sub(r'^- \*\*Turns:\*\* \d+', f'- **Turns:** {total_turns}', md_text, count=1, flags=re.MULTILINE)


def build_existing_title_map(chat_dir: Path, existing_files: list[str]) -> dict[str, str]:
	tmap: dict[str, str] = {}
	for rel in existing_files:
		p = Path(rel)
		if p.parent.name == 'canvas':
			tmap[p.stem] = rel
	return tmap


def backward_delta_sync_chat(item: dict, existing_meta: dict) -> dict:
	"""Sucht vom Chat-Ende rueckwaerts nach einem bekannten Turn-Hash und haengt nur das Delta an.
	Erwartet, dass open_chat() bereits auf diesem Chat ist (keine doppelte Navigation!).
	"""
	cid = item['cid']
	chat_dir = CHATS_DIR / cid
	known_hashes = set(existing_meta.get('turn_hashes') or [])
	if existing_meta.get('last_turn_hash'):
		known_hashes.add(existing_meta['last_turn_hash'])

	anchor_pos = None
	extracted = None
	prev_cnt, stable = 0, 0
	for _step in range(30):
		extracted = extract_visible_turns()
		turns = extracted.get('turns') or []
		for rev_i in range(len(turns) - 1, -1, -1):
			h = turn_hash(turns[rev_i].get('userText') or '', turns[rev_i].get('modelMd') or '')
			if h in known_hashes:
				anchor_pos = rev_i
				break
		if anchor_pos is not None:
			break
		cnt, _at_top = scroll_up_nudge()
		time.sleep(0.65)
		if cnt == prev_cnt:
			stable += 1
			if stable >= 4:
				break
		else:
			stable = 0
		prev_cnt = cnt

	turns = (extracted or {}).get('turns') or []
	if anchor_pos is None:
		return full_export_chat(item, existing_meta)

	delta_turns = turns[anchor_pos + 1 :]
	old_count = existing_meta.get('turns_count') or 0
	chat_md_path = chat_dir / 'chat.md'

	# Canvas-Chips aus Delta-Turns ODER (falls nur Canvas geaendert wurde) aus dem letzten Turn exportieren
	delta_canvas_titles = {ct for t in delta_turns for ct in (t.get('canvasChips') or [])}
	if not delta_turns and turns:
		delta_canvas_titles = set(turns[-1].get('canvasChips') or [])

	new_canvas, title_map = export_canvases(chat_dir, (extracted or {}).get('canvases') or [], only_titles=delta_canvas_titles)
	new_attachments, img_links = export_attachments(chat_dir, delta_turns, start_num=old_count + 1)

	if delta_turns and chat_md_path.exists():
		existing_md = chat_md_path.read_text(encoding='utf-8').rstrip() + '\n\n'
		existing_md = update_chat_md_turns_header(existing_md, old_count + len(delta_turns))
		new_md = '\n'.join(format_turns_md(delta_turns, old_count + 1, title_map, img_links))
		atomic_write_text(chat_md_path, existing_md + new_md)

	all_canvas = sorted(set(existing_meta.get('canvas_files') or []) | set(new_canvas))
	all_attachments = sorted(set(existing_meta.get('attachment_files') or []) | set(new_attachments))
	total_turns = old_count + len(delta_turns)
	new_hashes = (existing_meta.get('turn_hashes') or []) + [
		turn_hash(t.get('userText') or '', t.get('modelMd') or '') for t in delta_turns
	]

	last_u = (turns[-1].get('userText') or '') if turns else ''
	last_m = (turns[-1].get('modelMd') or '') if turns else ''
	last_cfp = canvas_fingerprint((turns[-1].get('canvasMeta') or []) if turns else [])
	now_iso = datetime.now(UTC).astimezone().isoformat(timespec='seconds')
	new_topics = ' | '.join((t.get('userText') or '')[:120].replace('\n', ' ') for t in delta_turns)
	scope_drift = (
		tr('chat.scope_drift_delta', LANG, count=len(delta_turns), topics=new_topics[:260])
		if delta_turns
		else existing_meta.get('scope_drift')
	)

	existing_meta.update(
		{
			'title': item['title'],
			'pinned': item['pinned'],
			'sidebar_index': item['sidebar_index'],
			'turns_count': total_turns,
			'last_turn_hash': turn_hash(last_u, last_m),
			'last_canvas_fp': last_cfp,
			'turn_hashes': new_hashes[-20:],
			'last_user_preview': last_u[:200],
			'canvas_files': all_canvas,
			'attachment_files': all_attachments,
			'scope_drift': scope_drift,
			'deleted_in_web': False,
			'last_synced': now_iso,
		}
	)
	atomic_write_json(chat_dir / 'meta.json', existing_meta)
	return existing_meta


def full_export_chat(item: dict, existing_meta: dict | None) -> dict:
	cid = item['cid']
	chat_dir = CHATS_DIR / cid
	chat_dir.mkdir(parents=True, exist_ok=True)

	prev_q, stable_q = 0, 0
	for _ in range(40):
		cnt, _at_top = scroll_up_nudge()
		if cnt == prev_q:
			stable_q += 1
			if stable_q >= 4:
				break
		else:
			stable_q = 0
		prev_q = cnt
		time.sleep(0.65)

	extracted = extract_visible_turns()
	turns = extracted.get('turns') or []
	exported_canvas, title_map = export_canvases(chat_dir, extracted.get('canvases') or [], only_titles=None)
	exported_attachments, img_links = export_attachments(chat_dir, turns, start_num=1)

	clean_url = extracted.get('url') or f'https://gemini.google.com/app/{cid}'
	md_lines = [
		f'# {item["title"]} (`{cid}`)',
		'',
		f'- **Chat-ID:** `{cid}`',
		f'- **Pinned:** {tr("chat.pinned_yes", LANG) if item["pinned"] else tr("chat.pinned_no", LANG)}',
		f'- **URL:** {clean_url}',
		f'- **Turns:** {len(turns)}',
		'',
		'---',
		'',
	] + format_turns_md(turns, 1, title_map, img_links)
	atomic_write_text(chat_dir / 'chat.md', '\n'.join(md_lines))

	last_u = (turns[-1].get('userText') or '') if turns else ''
	last_m = (turns[-1].get('modelMd') or '') if turns else ''
	last_cfp = canvas_fingerprint((turns[-1].get('canvasMeta') or []) if turns else [])
	turn_hashes = [turn_hash(t.get('userText') or '', t.get('modelMd') or '') for t in turns]
	now_iso = datetime.now(UTC).astimezone().isoformat(timespec='seconds')

	all_canvas = sorted(set((existing_meta or {}).get('canvas_files') or []) | set(exported_canvas))
	all_attachments = sorted(set((existing_meta or {}).get('attachment_files') or []) | set(exported_attachments))

	meta = {
		'cid': cid,
		'title': item['title'],
		'pinned': item['pinned'],
		'sidebar_index': item['sidebar_index'],
		'url': clean_url,
		'turns_count': len(turns),
		'last_turn_hash': turn_hash(last_u, last_m),
		'last_canvas_fp': last_cfp,
		'turn_hashes': turn_hashes[-20:],
		'last_user_preview': last_u[:200],
		'first_user_preview': ((turns[0].get('userText') or '')[:260]) if turns else '',
		'first_model_preview': ((turns[0].get('modelMd') or '')[:260]) if turns else '',
		'canvas_files': all_canvas,
		'attachment_files': all_attachments,
		'scope_baseline': (existing_meta or {}).get('scope_baseline') or '',
		'summary': (existing_meta or {}).get('summary') or '',
		'scope_drift': (existing_meta or {}).get('scope_drift'),
		'deleted_in_web': False,
		'last_synced': now_iso,
	}
	atomic_write_json(chat_dir / 'meta.json', meta)
	return meta


def delete_chat_in_web(cid: str) -> bool:
	"""Delete a single chat in Gemini Web via sidebar context menu (DE+EN). Returns True if verified gone."""
	ensure_sidebar_open()
	opened_menu = js(f"""(() => {{
	  const row = document.querySelector('[data-conversation-id="c_{cid}"]') ||
	              (document.querySelector('a[href*="{cid}"]') && document.querySelector('a[href*="{cid}"]').closest('[data-test-id="conversation"]'));
	  if (!row) return false;
	  row.scrollIntoView({{block: 'center'}});
	  row.dispatchEvent(new MouseEvent('mouseenter', {{bubbles: true}}));
	  const container = row.parentElement || row;
	  const menuBtn = container.querySelector('button[aria-label*="Optionen" i], button[aria-label*="More options" i], button[data-test-id="actions-menu-button"]');
	  if (!menuBtn) return false;
	  menuBtn.click();
	  return true;
	}})()""")
	if not opened_menu:
		return False
	time.sleep(0.5)

	clicked_delete = js(r"""(() => {
	  const items = Array.from(document.querySelectorAll('.mat-mdc-menu-content button, [role="menuitem"]'));
	  const del = items.find(b => /^(löschen|delete)$/i.test((b.innerText || '').trim()) || /delete-button/i.test(b.getAttribute('data-test-id') || ''));
	  if (!del) return false;
	  del.click();
	  return true;
	})()""")
	if not clicked_delete:
		return False
	time.sleep(0.5)

	confirmed = js(r"""(() => {
	  const dlg = document.querySelector('mat-dialog-container, [role="dialog"]');
	  if (!dlg) return false;
	  const btn = dlg.querySelector('button[data-test-id="confirm-button"]') ||
	              Array.from(dlg.querySelectorAll('button')).find(b => /^(löschen|delete)$/i.test((b.innerText || '').trim()));
	  if (!btn) return false;
	  btn.click();
	  return true;
	})()""")
	if not confirmed:
		return False

	for _ in range(15):
		time.sleep(0.3)
		still_there = js(f"""Boolean(document.querySelector('[data-conversation-id="c_{cid}"], a[href*="{cid}"]'))""")
		if not still_there:
			return True
	return False


# --- Main ---
def run_sync() -> None:
	mode = CFG.get('mode', 'sync')
	target_cids = set(CFG.get('cids') or [])
	dry_run = bool(CFG.get('dry_run', False))
	apply_deletes = bool(CFG.get('apply_deletes', False))
	purge_local = bool(CFG.get('purge_local', False))

	marked_deletes = list(CFG.get('marked_deletes') or parse_marked_deletions(BASE / 'sessions.md'))

	tabs = list_tabs()
	gem_tabs = [t for t in tabs if 'gemini.google.com/app' in (t.get('url') or '').lower()]
	if not gem_tabs:
		gem_tabs = [
			t
			for t in tabs
			if 'gemini.google.com' in (t.get('url') or '').lower() and '/share/' not in (t.get('url') or '').lower()
		]
	if gem_tabs:
		switch_tab(gem_tabs[0]['targetId'])
	else:
		new_tab('https://gemini.google.com/app')
	wait_for_load()
	time.sleep(0.5)

	state = json.loads(STATE_PATH.read_text(encoding='utf-8')) if STATE_PATH.exists() else {'chats': {}}
	live = load_sidebar()
	assert len(live) > 0, 'Sidebar ist leer (falscher Tab oder nicht eingeloggt) — breche ab!'
	live_cids = {x['cid'] for x in live}
	now_iso = datetime.now(UTC).astimezone().isoformat(timespec='seconds')

	report: dict = {
		'mode': mode,
		'dry_run': dry_run,
		'new': [],
		'updated_delta': [],
		'full_exported': [],
		'overview_indexed': [],
		'meta_only': [],
		'unchanged': [],
		'deleted_in_web': [],
		'marked_for_delete': marked_deletes,
		'applied_deletes': [],
		'failed': [],
	}

	# 1. Optionale bidirektionale Loeschungen (Feature 7)
	if marked_deletes:
		if apply_deletes and not dry_run:
			for dcid in marked_deletes:
				if dcid in live_cids:
					ok = delete_chat_in_web(dcid)
					if ok:
						live_cids.discard(dcid)
						live = [x for x in live if x['cid'] != dcid]
						cdir = CHATS_DIR / dcid
						if purge_local and cdir.exists():
							shutil.rmtree(cdir)
						elif (cdir / 'meta.json').exists():
							m = json.loads((cdir / 'meta.json').read_text(encoding='utf-8'))
							m['deleted_in_web'] = True
							m['last_synced'] = now_iso
							atomic_write_json(cdir / 'meta.json', m)
						report['applied_deletes'].append(dcid)
					else:
						report['failed'].append((dcid, 'delete_in_web_failed'))
		else:
			print(f'MARKED_FOR_DELETE (nicht ausgefuehrt, nutze --apply-deletes): {marked_deletes}')

	# 2. Im Web verschwundene Chats markieren (nur wenn kein --cid Filter aktiv ist)
	if not target_cids:
		for cid, old in list((state.get('chats') or {}).items()):
			if cid not in live_cids:
				mpath = CHATS_DIR / cid / 'meta.json'
				if mpath.exists() and not dry_run:
					m = json.loads(mpath.read_text(encoding='utf-8'))
					if not m.get('deleted_in_web'):
						m['deleted_in_web'] = True
						m['last_synced'] = now_iso
						atomic_write_json(mpath, m)
						report['deleted_in_web'].append((cid, old.get('title')))
				elif mpath.exists():
					report['deleted_in_web'].append((cid, old.get('title')))

	# 3. Live-Chats verarbeiten
	new_state_chats = dict(state.get('chats') or {})
	if not target_cids:
		new_state_chats = {}

	for item in live:
		cid = item['cid']
		if target_cids and cid not in target_cids:
			continue
		mpath = CHATS_DIR / cid / 'meta.json'
		existing_meta = json.loads(mpath.read_text(encoding='utf-8')) if mpath.exists() else None

		# Mode: overview (nur Sidebar-Index, kein Chat-Oeffnen!)
		if mode == 'overview':
			if existing_meta is None:
				meta = {
					'cid': cid,
					'title': item['title'],
					'pinned': item['pinned'],
					'sidebar_index': item['sidebar_index'],
					'url': f'https://gemini.google.com/app/{cid}',
					'turns_count': None,
					'last_turn_hash': None,
					'last_canvas_fp': '',
					'turn_hashes': [],
					'canvas_files': [],
					'attachment_files': [],
					'scope_baseline': '',
					'summary': '',
					'scope_drift': None,
					'deleted_in_web': False,
					'last_synced': now_iso,
				}
				if not dry_run:
					(CHATS_DIR / cid).mkdir(parents=True, exist_ok=True)
					atomic_write_json(mpath, meta)
				report['overview_indexed'].append((cid, item['title']))
			else:
				meta = existing_meta
				changed_meta = (
					meta.get('title') != item['title']
					or meta.get('pinned') != item['pinned']
					or meta.get('sidebar_index') != item['sidebar_index']
					or meta.get('deleted_in_web')
				)
				if changed_meta:
					meta.update(
						{
							'title': item['title'],
							'pinned': item['pinned'],
							'sidebar_index': item['sidebar_index'],
							'deleted_in_web': False,
							'last_synced': now_iso,
						}
					)
					if not dry_run:
						atomic_write_json(mpath, meta)
					report['meta_only'].append((cid, item['title']))
				else:
					report['unchanged'].append(cid)
			new_state_chats[cid] = {
				'title': meta['title'],
				'pinned': meta['pinned'],
				'sidebar_index': meta['sidebar_index'],
				'turns_count': meta.get('turns_count'),
				'last_turn_hash': meta.get('last_turn_hash'),
				'last_canvas_fp': meta.get('last_canvas_fp', ''),
				'canvas_count': len(meta.get('canvas_files') or []),
				'attachment_count': len(meta.get('attachment_files') or []),
			}
			continue

		# Mode: sync oder full (mit 1x Retry bei Fehler)
		meta = None
		last_err = None
		for _attempt in range(2):
			try:
				open_chat(cid, item['href'])
				if mode == 'full' or existing_meta is None or existing_meta.get('turns_count') is None:
					if dry_run:
						report['full_exported'].append((cid, item['title'], 'dry-run'))
						meta = existing_meta or {
							'title': item['title'],
							'pinned': item['pinned'],
							'sidebar_index': item['sidebar_index'],
						}
					else:
						meta = full_export_chat(item, existing_meta)
						if existing_meta is None or existing_meta.get('turns_count') is None:
							report['new'].append((cid, item['title'], meta['turns_count']))
						else:
							report['full_exported'].append((cid, item['title'], meta['turns_count']))
				else:
					cur_hash, cur_cfp = peek_last_turn_state()
					stored_hash = existing_meta.get('last_turn_hash')
					stored_cfp = existing_meta.get('last_canvas_fp')
					# Rueckwaertskompatibel: wenn altes meta.json noch kein last_canvas_fp hat,
					# nicht wegen fehlendem Feld neu syncen, sondern nur Feld nachpflegen.
					canvas_changed = (stored_cfp is not None) and (cur_cfp != stored_cfp)
					if cur_hash != stored_hash or canvas_changed:
						old_n = existing_meta.get('turns_count') or 0
						if dry_run:
							report['updated_delta'].append((cid, item['title'], old_n, 'changed'))
							meta = existing_meta
						else:
							meta = backward_delta_sync_chat(item, existing_meta)
							report['updated_delta'].append((cid, item['title'], old_n, meta['turns_count']))
					else:
						changed_meta = (
							existing_meta.get('title') != item['title']
							or existing_meta.get('pinned') != item['pinned']
							or existing_meta.get('sidebar_index') != item['sidebar_index']
							or existing_meta.get('deleted_in_web')
							or stored_cfp is None
						)
						meta = existing_meta
						if changed_meta:
							meta.update(
								{
									'title': item['title'],
									'pinned': item['pinned'],
									'sidebar_index': item['sidebar_index'],
									'last_canvas_fp': cur_cfp,
									'deleted_in_web': False,
									'last_synced': now_iso,
								}
							)
							if not dry_run:
								atomic_write_json(mpath, meta)
							report['meta_only'].append((cid, item['title']))
						else:
							report['unchanged'].append(cid)
				last_err = None
				break
			except Exception as e:
				last_err = str(e)
				time.sleep(1.0)

		if last_err is not None:
			report['failed'].append((cid, item['title'], last_err))
			if existing_meta:
				meta = existing_meta

		if meta:
			new_state_chats[cid] = {
				'title': meta.get('title', item['title']),
				'pinned': meta.get('pinned', item['pinned']),
				'sidebar_index': meta.get('sidebar_index', item['sidebar_index']),
				'turns_count': meta.get('turns_count'),
				'last_turn_hash': meta.get('last_turn_hash'),
				'last_canvas_fp': meta.get('last_canvas_fp', ''),
				'canvas_count': len(meta.get('canvas_files') or []),
				'attachment_count': len(meta.get('attachment_files') or []),
			}

	if not dry_run:
		atomic_write_json(
			STATE_PATH,
			{
				'last_sync': now_iso,
				'total_live': len(live),
				'chats': new_state_chats,
			},
		)
		rebuild_stats = rebuild_sessions(BASE, preserve_marked=not apply_deletes, lang=LANG)
		report['sessions_rebuilt'] = rebuild_stats

	print('SYNC_REPORT:', json.dumps(report, ensure_ascii=False, indent=2))


run_sync()
