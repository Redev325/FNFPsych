#!/usr/bin/env python3
import argparse
import base64
import html
import mimetypes
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

OVERRIDES = {
    ".js": "text/javascript", ".json": "application/json", ".xml": "application/xml",
    ".txt": "text/plain", ".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff",
    ".woff2": "font/woff2", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav",
    ".mp4": "video/mp4", ".webm": "video/webm", ".png": "image/png", ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml",
    ".bin": "application/octet-stream"
}

BOOTSTRAP = r"""
(function () {
  "use strict";
  var nodes = document.querySelectorAll("script[data-psych-engine-asset]");
  var assets = new Map(), requests = [], missing = [], audioStarts = 0, mediaPlays = 0;
  var baseDir = decodeURIComponent(location.pathname.replace(/[^/]*$/, ""));
  var nativeOpen = XMLHttpRequest.prototype.open;
  var nativeSend = XMLHttpRequest.prototype.send;
  var nativeSetRequestHeader = XMLHttpRequest.prototype.setRequestHeader;
  var nativeFetch = window.fetch ? window.fetch.bind(window) : null;

  function decoded(s) { try { return decodeURIComponent(s); } catch (_) { return s; } }
  function normalize(value) {
    if (value == null) return null;
    value = String(value);
    if (/^(data:|blob:|javascript:)/i.test(value)) return null;
    try {
      var p = new URL(value, document.baseURI).pathname;
      p = decoded(p).replace(/\\/g, "/");
      if (p.indexOf(baseDir) === 0) p = p.slice(baseDir.length);
      else p = p.replace(/^\/+/, "");
      return p.replace(/^\.\/+/, "").replace(/\/+/g, "/");
    } catch (_) {
      return decoded(value.split("#")[0].split("?")[0]).replace(/\\/g, "/").replace(/^\.\/+/, "").replace(/^\/+/, "");
    }
  }
  nodes.forEach(function (n) {
    var key = n.getAttribute("data-psych-engine-asset");
    if (key) assets.set(key, { data: (n.textContent || "").trim(), mime: n.getAttribute("data-psych-engine-mime") || "application/octet-stream", uri: null });
  });
  function find(value) {
    var key = normalize(value);
    if (key == null) return null;
    var entry = assets.get(key);
    if (!entry) {
      var lower = key.toLowerCase();
      assets.forEach(function (v, k) { if (!entry && k.toLowerCase() === lower) entry = v; });
    }
    if (!entry && /^(assets|flixel|manifest)\//i.test(key) && missing.indexOf(key) < 0) missing.push(key);
    return entry || null;
  }
  function bytes(entry) {
    var binary = atob(entry.data), result = new Uint8Array(binary.length);
    for (var i = 0; i < binary.length; i++) result[i] = binary.charCodeAt(i);
    return result;
  }
  function uri(entry) {
    if (!entry) return null;
    if (!entry.uri) entry.uri = "data:" + entry.mime + ";base64," + entry.data;
    return entry.uri;
  }
  function record(kind, url) {
    requests.push({ kind: kind, url: String(url), key: normalize(url) });
    if (requests.length > 12000) requests.shift();
  }
  function patchSrc(proto) {
    if (!proto) return;
    var d = Object.getOwnPropertyDescriptor(proto, "src");
    if (!d || !d.set) return;
    Object.defineProperty(proto, "src", {
      configurable: d.configurable, enumerable: d.enumerable, get: d.get,
      set: function (value) {
        var entry = find(value);
        if (entry) { record("src", value); return d.set.call(this, uri(entry)); }
        return d.set.call(this, value);
      }
    });
  }
  patchSrc(window.HTMLImageElement && HTMLImageElement.prototype);
  patchSrc(window.HTMLMediaElement && HTMLMediaElement.prototype);
  patchSrc(window.HTMLSourceElement && HTMLSourceElement.prototype);

  var nativeSetAttribute = Element.prototype.setAttribute;
  Element.prototype.setAttribute = function (name, value) {
    if (String(name).toLowerCase() === "src") {
      var isMedia = this instanceof HTMLImageElement || this instanceof HTMLMediaElement ||
        (window.HTMLSourceElement && this instanceof HTMLSourceElement);
      if (isMedia) {
        var entry = find(value);
        if (entry) { record("setAttribute-src", value); value = uri(entry); }
      }
    }
    return nativeSetAttribute.call(this, name, value);
  };

  XMLHttpRequest.prototype.open = function (method, url) {
    this.__psychEntry = String(method).toUpperCase() === "GET" ? find(url) : null;
    this.__psychUrl = url;
    this.__psychAbort = false;
    if (this.__psychEntry) {
      record("xhr", url);
      this.__psychAsync = arguments.length < 3 || arguments[2] !== false;
      this.__psychState = 1;
      this.__psychHeaders = {};
      var self = this;
      Object.defineProperties(this, {
        readyState: { configurable: true, get: function () { return self.__psychState; } },
        status: { configurable: true, get: function () { return self.__psychState === 4 ? 200 : 0; } },
        statusText: { configurable: true, get: function () { return self.__psychState === 4 ? "OK" : ""; } },
        responseURL: { configurable: true, get: function () { return String(self.__psychUrl || ""); } }
      });
      this.getResponseHeader = function (name) { return String(name).toLowerCase() === "content-type" ? self.__psychEntry.mime : null; };
      this.getAllResponseHeaders = function () { return "content-type: " + self.__psychEntry.mime + "\r\n"; };
      return;
    }
    return nativeOpen.apply(this, arguments);
  };
  XMLHttpRequest.prototype.setRequestHeader = function (name, value) {
    if (this.__psychEntry) {
      this.__psychHeaders[String(name).toLowerCase()] = String(value);
      return;
    }
    return nativeSetRequestHeader.apply(this, arguments);
  };
  XMLHttpRequest.prototype.send = function () {
    var entry = this.__psychEntry;
    if (!entry) return nativeSend.apply(this, arguments);
    var xhr = this;
    Object.defineProperties(xhr, {
      response: { configurable: true, get: function () { return xhr.__psychResponse; } },
      responseText: { configurable: true, get: function () { return xhr.__psychText || ""; } }
    });
    function finish() {
      if (xhr.__psychAbort) return;
      var data = bytes(entry), type = xhr.responseType || "", text = null, response;
      if (type === "arraybuffer") response = data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength);
      else if (type === "blob") response = new Blob([data], { type: entry.mime });
      else {
        text = new TextDecoder("utf-8").decode(data);
        if (type === "json") { try { response = JSON.parse(text); } catch (_) { response = null; } }
        else if (type === "document") response = new DOMParser().parseFromString(text, "text/xml");
        else response = text;
      }
      xhr.__psychText = text;
      xhr.__psychResponse = response;
      xhr.__psychState = 2; xhr.dispatchEvent(new Event("readystatechange"));
      xhr.__psychState = 3; xhr.dispatchEvent(new Event("readystatechange"));
      var progress;
      try { progress = new ProgressEvent("progress", { lengthComputable: true, loaded: data.length, total: data.length }); }
      catch (_) { progress = new Event("progress"); }
      xhr.dispatchEvent(progress);
      xhr.__psychState = 4; xhr.dispatchEvent(new Event("readystatechange"));
      xhr.dispatchEvent(new Event("load")); xhr.dispatchEvent(new Event("loadend"));
    }
    if (xhr.__psychAsync) setTimeout(finish, 0); else finish();
  };
  var nativeAbort = XMLHttpRequest.prototype.abort;
  XMLHttpRequest.prototype.abort = function () {
    if (this.__psychEntry) { this.__psychAbort = true; this.__psychState = 0; return; }
    return nativeAbort.apply(this, arguments);
  };
  if (nativeFetch) {
    window.fetch = function (input, init) {
      var url = typeof input === "string" ? input : input && input.url;
      var entry = find(url);
      if (!entry) return nativeFetch(input, init);
      record("fetch", url);
      var data = bytes(entry);
      return Promise.resolve(new Response(data, { status: 200, headers: { "Content-Type": entry.mime } }));
    };
  }
  if (window.AudioBufferSourceNode) {
    var start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function () { audioStarts++; return start.apply(this, arguments); };
  }
  if (window.HTMLMediaElement) {
    var play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () { mediaPlays++; return play.apply(this, arguments); };
  }

  window.__PSYCH_ASSETS_READY = true;
  window.__PSYCH_ASSET_COUNT = assets.size;
  window.__PSYCH_ASSET_REQUESTS = requests;
  window.__PSYCH_MISSING_ASSETS = missing;
  window.__PSYCH_AUDIO_STARTS = function () { return audioStarts; };
  window.__PSYCH_MEDIA_PLAYS = function () { return mediaPlays; };

  var node = document.getElementById("psych-engine-js-data");
  if (!node) throw new Error("Psych Engine JS payload was not embedded");
  var raw = atob((node.textContent || "").trim()), rawBytes = new Uint8Array(raw.length);
  for (var j = 0; j < raw.length; j++) rawBytes[j] = raw.charCodeAt(j);
  var script = document.createElement("script");
  script.text = new TextDecoder("utf-8").decode(rawBytes);
  document.head.appendChild(script);
})();
"""

def mime_for(path: Path) -> str:
    return OVERRIDES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"

def data_uri(path: Path) -> str:
    return "data:" + mime_for(path) + ";base64," + base64.b64encode(path.read_bytes()).decode("ascii")

def find_local(reference: str, root: Path):
    parsed = urlsplit(reference.strip())
    if not parsed.path or parsed.path.startswith(("/", "//")) or parsed.scheme:
        return None
    rel = unquote(parsed.path).replace("\\", "/").removeprefix("./")
    candidate = (root / rel).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build_dir", type=Path)
    ap.add_argument("output_html", type=Path)
    args = ap.parse_args()
    root, output = args.build_dir.resolve(), args.output_html.resolve()
    index, engine_js, manifest = root / "index.html", root / "PsychEngine.js", root / "manifest/default.json"
    for f in (index, engine_js, manifest):
        if not f.is_file():
            raise SystemExit("Missing required HTML5 build file: " + str(f))

    page = index.read_text(encoding="utf-8")
    page = re.sub(r"\s*<script\b[^>]*\bsrc=[\"']\./PsychEngine\.js[\"'][^>]*>\s*</script>", "", page, flags=re.I)

    def replace_url(m):
        local = find_local(m.group(2), root)
        return "url('" + data_uri(local) + "')" if local else m.group(0)
    page = re.sub(r"url\(\s*(['\"]?)(.*?)\1\s*\)", replace_url, page, flags=re.I)

    def replace_icon(m):
        local = find_local(m.group(2), root)
        return m.group(1) + '"' + data_uri(local) + '"' if local else m.group(0)
    page = re.sub(r'(<link\b[^>]*\brel=["\'](?:shortcut icon|icon)["\'][^>]*\bhref=)["\']([^"\']+)["\']',
                  replace_icon, page, flags=re.I)

    marker = '<div id="openfl-content"></div>'
    if marker not in page:
        raise SystemExit("OpenFL canvas container was not found")
    embed = re.search(r"(<script\b[^>]*>\s*lime\.embed\s*\()", page, flags=re.I)
    if not embed:
        raise SystemExit("lime.embed startup call was not found")
    if "</script" in BOOTSTRAP.lower():
        raise SystemExit("Unsafe closing script sequence inside bootstrap")

    files = [(p.relative_to(root).as_posix(), p) for p in sorted(root.rglob("*"))
             if p.is_file() and p.name not in ("index.html", "PsychEngine.js")]
    raw_bytes = sum(p.stat().st_size for _, p in files) + engine_js.stat().st_size
    prefix, suffix = page.split(marker, 1)
    suffix = suffix.replace(embed.group(1), "<script>\n" + BOOTSTRAP + "\n</script>\n" + embed.group(1), 1)
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", encoding="utf-8", newline="") as out:
        out.write(prefix + marker + "\n")
        for i, (relative, f) in enumerate(files, 1):
            encoded = base64.b64encode(f.read_bytes()).decode("ascii")
            out.write('<script type="application/octet-stream" data-psych-engine-asset="'
                      + html.escape(relative, quote=True) + '" data-psych-engine-mime="'
                      + html.escape(mime_for(f), quote=True) + '">' + encoded + "</script>\n")
            if i % 100 == 0:
                print("Embedded " + str(i) + "/" + str(len(files)) + " assets", flush=True)
        engine_b64 = base64.b64encode(engine_js.read_bytes()).decode("ascii")
        out.write('<script type="application/octet-stream" id="psych-engine-js-data">'
                  + engine_b64 + "</script>\n" + suffix)

    size = output.stat().st_size
    print("Asset count:", len(files))
    print("Raw payload bytes:", raw_bytes)
    print("Standalone HTML bytes:", size)
    print("Output:", output)
    if size <= raw_bytes:
        raise SystemExit("Standalone HTML size validation failed")
    with output.open("rb") as f:
        header = f.read(1024 * 1024)
    if b'./PsychEngine.js' in header:
        raise SystemExit("External PsychEngine.js link remains")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
