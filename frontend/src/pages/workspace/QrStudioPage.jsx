import React, { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Download, Link2, Search } from 'lucide-react';
import { Badge, Button, Card, CopyButton, EmptyState, ErrorState, Skeleton, SkeletonRows } from '../../components/ui';
import { useLinks } from '../../hooks/useLinks';
import { formatFullShortUrl, formatShortUrl, truncateText } from '../../lib/formatters';
import { downloadQrPng, downloadQrSvg, generateQrPngDataUrl } from '../../lib/qr';

const SIZE_MIN = 160;
const SIZE_MAX = 640;

export function QrStudioPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedId = searchParams.get('link');

  const { links, loading, error, refetch } = useLinks();
  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState(requestedId || null);

  const [fgColor, setFgColor] = useState('#141513');
  const [bgColor, setBgColor] = useState('#FFFFFF');
  const [size, setSize] = useState(320);

  const [previewUrl, setPreviewUrl] = useState('');
  const [generating, setGenerating] = useState(false);

  useEffect(() => {
    if (loading || links.length === 0) return;
    if (requestedId && links.some((l) => l.id === requestedId)) {
      setSelectedId(requestedId);
    } else if (!selectedId || !links.some((l) => l.id === selectedId)) {
      setSelectedId(links[0].id);
    }
  }, [links, loading, requestedId, selectedId]);

  const filteredLinks = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return links;
    return links.filter((l) => l.alias.toLowerCase().includes(q) || l.destinationUrl.toLowerCase().includes(q));
  }, [links, search]);

  const selectedLink = useMemo(() => links.find((l) => l.id === selectedId) ?? null, [links, selectedId]);
  const fullUrl = selectedLink ? formatFullShortUrl(selectedLink.alias) : '';
  const shortDisplay = selectedLink ? formatShortUrl(selectedLink.alias) : '';

  useEffect(() => {
    if (!selectedLink) {
      setPreviewUrl('');
      return undefined;
    }
    let active = true;
    setGenerating(true);
    generateQrPngDataUrl(fullUrl, { size, darkColor: fgColor, lightColor: bgColor })
      .then((url) => {
        if (active) setPreviewUrl(url);
      })
      .finally(() => {
        if (active) setGenerating(false);
      });
    return () => {
      active = false;
    };
  }, [selectedLink, fullUrl, size, fgColor, bgColor]);

  const handleSelectLink = (link) => {
    setSelectedId(link.id);
    setSearchParams({ link: link.id }, { replace: true });
  };

  return (
    <div className="space-y-4">
      <div>
        <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-muted">Workspace // Studio</p>
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-ink mt-0.5">QR codes</h1>
      </div>

      {error && <ErrorState title="Unable to load links" message={error} onRetry={refetch} />}

      {!error && !loading && links.length === 0 && (
        <EmptyState
          icon={Link2}
          title="No links yet."
          description="Create a short link first so you can customize and download its QR code."
          action={
            <Link to="/links/new">
              <Button variant="pulse">Create your first link</Button>
            </Link>
          }
        />
      )}

      {!error && (loading || links.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          <Card padded={false} className="lg:col-span-4 overflow-hidden">
            <div className="p-3 border-b border-border">
              <div className="relative">
                <Search className="w-4 h-4 text-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search links..."
                  aria-label="Search links for QR studio"
                  className="w-full min-h-[44px] pl-9 pr-3 bg-surface border border-border-strong text-sm text-ink placeholder:text-muted/70 focus:outline-none focus:ring-2 focus:ring-ink"
                />
              </div>
            </div>

            {loading ? (
              <div className="p-3">
                <SkeletonRows rows={5} />
              </div>
            ) : filteredLinks.length === 0 ? (
              <p className="p-6 text-sm text-muted text-center">No matching links found.</p>
            ) : (
              <ul className="divide-y divide-border max-h-[calc(100vh-190px)] min-h-[280px] overflow-y-auto" role="listbox" aria-label="Select a link">
                {filteredLinks.map((link) => {
                  const isSelected = link.id === selectedId;
                  return (
                    <li key={link.id} role="option" aria-selected={isSelected}>
                      <button
                        type="button"
                        onClick={() => handleSelectLink(link)}
                        className={`w-full min-h-[52px] px-3.5 py-2.5 text-left flex items-center justify-between gap-2.5 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ink ${
                          isSelected ? 'bg-obsidian text-canvas' : 'bg-surface hover:bg-surface-muted/60 text-ink'
                        }`}
                      >
                        <div className="min-w-0">
                          <div className={`font-mono text-xs sm:text-sm font-semibold truncate ${isSelected ? 'text-pulse' : 'text-ink'}`}>
                            {formatShortUrl(link.alias)}
                          </div>
                          <div className={`font-mono text-[10px] truncate ${isSelected ? 'text-canvas/65' : 'text-muted'}`}>
                            {truncateText(link.destinationUrl, 28)}
                          </div>
                        </div>
                        <Badge status={link.status} />
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>

          <Card className="lg:col-span-8 p-4 sm:p-5 space-y-4">
            {loading || !selectedLink ? (
              <div className="flex flex-col items-center gap-4 py-8">
                <Skeleton className="w-56 h-56" />
                <Skeleton className="h-5 w-48" />
              </div>
            ) : (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
                  <div className="min-w-0">
                    <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">Live preview</p>
                    <h2 className="font-mono text-lg sm:text-xl font-bold text-ink truncate">{shortDisplay}</h2>
                  </div>
                  <CopyButton value={fullUrl} label="Copy link" />
                </div>

                {/* Preview + Controls side-by-side so everything fits in one laptop viewport */}
                <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
                  <div className="md:col-span-5 flex items-center justify-center p-4 bg-canvas border border-border">
                    <div className="p-3 border border-border-strong transition-all" style={{ backgroundColor: bgColor }}>
                      {generating || !previewUrl ? (
                        <Skeleton className="w-48 h-48" />
                      ) : (
                        <img
                          src={previewUrl}
                          alt={`QR code preview for ${shortDisplay}`}
                          className="block w-full max-w-[216px] aspect-square object-contain"
                        />
                      )}
                    </div>
                  </div>

                  <div className="md:col-span-7 space-y-4">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label htmlFor="qr-fg-color" className="block font-mono text-[11px] uppercase tracking-[0.14em] text-muted mb-1">
                          Foreground
                        </label>
                        <div className="flex items-center gap-2.5 min-h-[44px] px-3 bg-surface border border-border-strong">
                          <input
                            id="qr-fg-color"
                            type="color"
                            value={fgColor}
                            onChange={(e) => setFgColor(e.target.value)}
                            className="w-7 h-7 cursor-pointer border-0 bg-transparent p-0"
                          />
                          <span className="font-mono text-xs text-ink uppercase">{fgColor}</span>
                        </div>
                      </div>

                      <div>
                        <label htmlFor="qr-bg-color" className="block font-mono text-[11px] uppercase tracking-[0.14em] text-muted mb-1">
                          Background
                        </label>
                        <div className="flex items-center gap-2.5 min-h-[44px] px-3 bg-surface border border-border-strong">
                          <input
                            id="qr-bg-color"
                            type="color"
                            value={bgColor}
                            onChange={(e) => setBgColor(e.target.value)}
                            className="w-7 h-7 cursor-pointer border-0 bg-transparent p-0"
                          />
                          <span className="font-mono text-xs text-ink uppercase">{bgColor}</span>
                        </div>
                      </div>
                    </div>

                    <div>
                      <div className="flex items-center justify-between mb-1">
                        <label htmlFor="qr-size" className="font-mono text-[11px] uppercase tracking-[0.14em] text-muted">
                          Export size
                        </label>
                        <span className="font-mono text-xs font-semibold text-ink tabular-nums">
                          {size} × {size} px
                        </span>
                      </div>
                      <input
                        id="qr-size"
                        type="range"
                        min={SIZE_MIN}
                        max={SIZE_MAX}
                        step={32}
                        value={size}
                        onChange={(e) => setSize(Number(e.target.value))}
                        className="w-full accent-ink cursor-pointer min-h-[44px]"
                      />
                    </div>

                    <div className="flex flex-wrap gap-2.5 pt-1">
                      <Button
                        variant="pulse"
                        size="md"
                        className="flex-1 min-w-[140px]"
                        onClick={() =>
                          downloadQrPng(fullUrl, `${selectedLink.alias}-qr.png`, {
                            size,
                            darkColor: fgColor,
                            lightColor: bgColor,
                          })
                        }
                      >
                        <Download className="w-4 h-4" />
                        Download PNG
                      </Button>
                      <Button
                        variant="secondary"
                        size="md"
                        className="flex-1 min-w-[140px]"
                        onClick={() =>
                          downloadQrSvg(fullUrl, `${selectedLink.alias}-qr.svg`, {
                            size,
                            darkColor: fgColor,
                            lightColor: bgColor,
                          })
                        }
                      >
                        <Download className="w-4 h-4" />
                        Download SVG
                      </Button>
                    </div>
                  </div>
                </div>
              </>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
