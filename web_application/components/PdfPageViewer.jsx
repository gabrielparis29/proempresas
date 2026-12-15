import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react'
import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

const PAGE_MARGIN = 32

// A continuous-scroll PDF viewer rendered with pdf.js instead of the browser's native <iframe>
// viewer -- the native viewer is served from a presigned, cross-origin storage URL, so there's no
// way to read its scroll position or current page from here. Rendering pages ourselves is what
// lets ActaScreen's index highlight the section the user has actually scrolled to, not only the
// one they last clicked, and exposes scrollToPage so clicking an index item still jumps there.
const PdfPageViewer = forwardRef(function PdfPageViewer({ url, className, onVisiblePageChange, onPageCountChange, onLoadProgress, onError }, ref) {
  const containerRef = useRef(null)
  const pageElsRef = useRef([])
  const pdfRef = useRef(null)
  const viewportsRef = useRef([])
  const [pageCount, setPageCount] = useState(0)

  useImperativeHandle(ref, () => ({
    scrollToPage(pageNumber) {
      pageElsRef.current[pageNumber - 1]?.scrollIntoView({ block: 'start' })
    },
  }))

  // Loads the document and every page's own intrinsic size up front -- cheap (metadata only, no
  // render) -- so each page's placeholder is sized correctly before it actually renders. Without
  // that, later pages popping to their real height as they scroll into view would keep shifting
  // the scrollbar and throw off scrollToPage.
  useEffect(() => {
    if (!url) return undefined
    let cancelled = false
    let loadingTask = null
    setPageCount(0)
    pageElsRef.current = []
    viewportsRef.current = []
    onLoadProgress?.(null)
    console.log('[PdfPageViewer] loading document', url)
    // shortcut: a stalled connection (a network blip, a dead TCP connection) can leave fetch()
    // neither resolving nor rejecting, hanging the viewer forever with zero feedback -- this
    // guarantees a visible failure instead of silence. Rearmed on every onProgress tick instead
    // of one fixed deadline for the whole load, so a big Acta that's still genuinely downloading
    // (just slowly) isn't cut off mid-transfer, while a connection that's gone fully silent --
    // confirmed for real: the progress bar freezes at whatever percent it stalled on instead of
    // climbing -- still surfaces Reintentar within 10s instead of leaving it frozen for 30.
    let timeoutId = null
    function armStallTimer() {
      clearTimeout(timeoutId)
      timeoutId = setTimeout(() => {
        if (cancelled) return
        cancelled = true
        console.error('[PdfPageViewer] document load stalled (no progress for 10s), aborting')
        loadingTask?.destroy()
        onError?.()
      }, 10000)
    }
    armStallTimer()
    import('pdfjs-dist')
      .then(({ getDocument, GlobalWorkerOptions }) => {
        GlobalWorkerOptions.workerSrc = pdfWorkerUrl
        loadingTask = getDocument({ url })
        loadingTask.onProgress = (progress) => {
          if (cancelled) return
          armStallTimer()
          onLoadProgress?.(progress)
        }
        return loadingTask.promise
      })
      .then(async (pdf) => {
        if (cancelled) return
        pdfRef.current = pdf
        const width = (containerRef.current?.clientWidth ?? 800) - PAGE_MARGIN
        const viewports = []
        for (let i = 1; i <= pdf.numPages; i++) {
          const page = await pdf.getPage(i)
          const unscaled = page.getViewport({ scale: 1 })
          viewports.push({ width, height: (width / unscaled.width) * unscaled.height, scale: width / unscaled.width })
        }
        if (cancelled) return
        viewportsRef.current = viewports
        console.log(`[PdfPageViewer] document metadata loaded: ${pdf.numPages} pages`)
        clearTimeout(timeoutId)
        setPageCount(pdf.numPages)
        onPageCountChange?.(pdf.numPages)
      })
      .catch((err) => {
        if (cancelled) return
        cancelled = true
        clearTimeout(timeoutId)
        console.error('[PdfPageViewer] failed to load the document (getDocument/metadata phase)', err)
        onError?.()
      })
    return () => {
      cancelled = true
      clearTimeout(timeoutId)
      // Actually cancels the abandoned load's in-flight requests instead of merely ignoring its
      // result -- without this, React StrictMode's dev-only double-invoke (and any other case
      // where `url` changes before the first load finishes) leaves two concurrent loads of the
      // same file racing each other, which can corrupt the first one's stream ("Error in input
      // stream" / UnknownErrorException from pdf.js) instead of cleanly no-opping.
      loadingTask?.destroy()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url])

  // Lazily renders each page's canvas once it scrolls near the viewport.
  useEffect(() => {
    if (!pageCount) return undefined
    const pdf = pdfRef.current
    const rendered = new Set()
    function renderPage(index, isRetry = false) {
      if ((!isRetry && rendered.has(index)) || !pdf) return
      rendered.add(index)
      const canvas = pageElsRef.current[index]?.querySelector('canvas')
      const viewportInfo = viewportsRef.current[index]
      if (!canvas || !viewportInfo) return
      pdf.getPage(index + 1).then((page) => {
        const viewport = page.getViewport({ scale: viewportInfo.scale })
        // Rendered at the screen's actual pixel density, not just its CSS pixel size -- without
        // this a canvas sized for a 1x screen gets upscaled by the browser on any Retina/HiDPI
        // display, which is the blur.
        const outputScale = window.devicePixelRatio || 1
        canvas.width = Math.ceil(viewport.width * outputScale)
        canvas.height = Math.ceil(viewport.height * outputScale)
        const transform = outputScale === 1 ? null : [outputScale, 0, 0, outputScale, 0, 0]
        return page.render({ canvasContext: canvas.getContext('2d'), viewport, transform }).promise
      }).catch((err) => {
        // Retries a transient failure (a dropped range request, an expired signed URL mid-session)
        // exactly once instead of leaving the canvas permanently blank with no sign anything went
        // wrong; a failure that survives the retry is rare enough to surface instead of hide.
        if (!isRetry) {
          console.warn(`[PdfPageViewer] page ${index + 1} failed to render, retrying`, err)
          renderPage(index, true)
        } else {
          console.error(`[PdfPageViewer] page ${index + 1} failed to render after retry`, err)
          onError?.()
        }
      })
    }
    const observer = new IntersectionObserver(
      (entries) => entries.forEach((entry) => {
        if (entry.isIntersecting) renderPage(Number(entry.target.dataset.pageIndex))
      }),
      { root: containerRef.current, rootMargin: '800px 0px' },
    )
    pageElsRef.current.forEach((el) => el && observer.observe(el))
    return () => observer.disconnect()
  }, [pageCount])

  // The current page is whichever one's top has scrolled past a line a quarter of the way down
  // the viewport -- steadier than picking "most visible" off intersection ratios, which flickers
  // between two pages right at the boundary between them.
  useEffect(() => {
    if (!pageCount) return undefined
    const container = containerRef.current
    if (!container) return undefined
    let frame = null
    function update() {
      frame = null
      const line = container.getBoundingClientRect().top + container.clientHeight * 0.25
      let current = 1
      for (let i = 0; i < pageCount; i++) {
        const el = pageElsRef.current[i]
        if (el && el.getBoundingClientRect().top <= line) current = i + 1
        else break
      }
      onVisiblePageChange?.(current)
    }
    function onScroll() {
      if (frame == null) frame = requestAnimationFrame(update)
    }
    container.addEventListener('scroll', onScroll, { passive: true })
    update()
    return () => {
      container.removeEventListener('scroll', onScroll)
      if (frame != null) cancelAnimationFrame(frame)
    }
  }, [pageCount, onVisiblePageChange])

  return (
    <div ref={containerRef} className={className}>
      {Array.from({ length: pageCount }, (_, i) => (
        <div
          key={i}
          className="pdf-page"
          data-page-index={i}
          ref={(el) => { pageElsRef.current[i] = el }}
          style={viewportsRef.current[i] ? { width: viewportsRef.current[i].width, height: viewportsRef.current[i].height } : undefined}
        >
          <canvas />
        </div>
      ))}
    </div>
  )
})

export default PdfPageViewer
