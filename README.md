# vLLM-serving

Servicio de vLLM para el agente de validación de suelos: convierte documentos
**PDF → Markdown** usando el modelo VLM **MinerU2.5-Pro (1.2B)**.

## Arquitectura

- **Servidor**: contenedor `vllm/vllm-openai` que sirve el modelo
  `opendatalab/MinerU2.5-Pro-2604-1.2B` con API compatible con OpenAI.
- **Cliente**: `mineru-vl-utils` con backend `http-client`, que hace el
  pre/post-procesado de imágenes y arma el Markdown (`two_step_extract` + `json2md`).

> 🔒 **Versión de vLLM: usar EXACTAMENTE `v0.11.2`** (fijada en `Dockerfile.vLLM`).
> Es la que MinerU certifica para este modelo. NO cambiar a `:latest` ni a `0.10.x`:
> - `0.10.1.1` → demasiado vieja: carga sólo `Qwen3-0.6B` (sin visión).
> - `0.23.0` (latest) → carga el modelo pero genera basura (`!!!!`, NaN); ninguna
>   perilla (attention backend, `--enforce-eager`, sampler) lo corrige.

> ⚠️ Comparte puerto (`8003`) y GPU (`0`) con el servicio de Gemma.
> **No los ejecutes a la vez** — detén Gemma antes de levantar este.

## Despliegue

```bash
cp .env.example .env      # añade tu HF_TOKEN
docker compose up -d --build
./wait_health.sh          # espera a que cargue el modelo (~minutos)
```

## Uso (cliente)

```bash
pip install "mineru-vl-utils" pillow python-dotenv pymupdf
python test.py /ruta/a/documento.pdf      # o una imagen .png/.jpg
```

El cliente convierte cada página a imagen y extrae los bloques estructurados;
`json2md` produce el Markdown final (con fusión de párrafos truncados).

### Convertir un PDF completo desde tu PC

El servicio corre en el servidor con GPUs (`AI_TEAM_SERVER=http://10.8.0.11`,
puerto `8003`). Coloca el PDF en `_docs/example/` y ejecuta el script desde tu
PC: rasteriza las páginas localmente, las envía al servidor y guarda el `.md`
junto al PDF.

```bash
pip install -r requirements.txt
cp .env.example .env                       # AI_TEAM_SERVER ya apunta a 10.8.0.11
python pdf_to_markdown.py mi_documento.pdf
# → genera _docs/example/mi_documento.md
```

Opciones: `--dpi 200` (resolución de rasterizado), `--image-analysis`
(analiza imágenes/charts dentro de la página), `--server URL` (sobrescribe host).

**Gráficas / figuras.** MinerU detecta las gráficas e imágenes pero **no las
embebe** (solo las interpreta). Por defecto, `pdf_to_markdown.py` recorta cada
bloque `chart`/`image` de la página, lo guarda como `<nombre>_images/figura_NNN.png`
y deja la referencia `![figura](...)` en su sitio dentro del `.md`. Desactívalo
con `--no-figures`. Sube `--dpi` (p.ej. 300) si quieres recortes más nítidos.

**Imágenes embebidas (base64).** Otras imágenes (p.ej. dentro de tablas) llegan en base64 e inflan el `.md`.
Por defecto se **eliminan**. Con `--placeholder` se **extraen a `<nombre>_images/`
y se enlazan** desde el markdown:

```bash
python pdf_to_markdown.py doc.pdf                    # elimina las imágenes
python pdf_to_markdown.py doc.pdf --placeholder      # las guarda en doc_images/ y enlaza (alt "[imagen]")
python pdf_to_markdown.py doc.pdf --placeholder "[foto]"   # alt personalizado
python pdf_to_markdown.py doc.pdf --keep-images      # las deja embebidas en base64
```

Para limpiar/extraer de un `.md` ya generado: `python strip_base64.py doc.md --in-place [--save-images doc_images]`.

## Parámetros clave del servidor

| Flag | Valor | Motivo |
|------|-------|--------|
| `--served-model-name` | `MinerU2.5-Pro` | nombre lógico del modelo en la API |
| `--logits-processors` | `mineru_vl_utils:MinerULogitsProcessor` | evita repeticiones (obligatorio, vLLM ≥ 0.10.1) |
| `--gpu-memory-utilization` | `0.90` | el modelo es pequeño → casi toda la VRAM va a KV-cache |
| `device_ids` | `["0"]` | 1 sola GPU; no requiere tensor-parallel |
| imagen base | `vllm/vllm-openai:v0.11.2` | única versión que carga el modelo y NO genera basura (ver Arquitectura) |
