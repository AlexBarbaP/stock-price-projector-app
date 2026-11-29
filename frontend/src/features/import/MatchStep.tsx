import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { AlertCircle, AlertTriangle, Check, Search, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import type {
  ImportPreviewResponse,
  ListingResponse,
  ListingSuggestionResponse,
  ProductMatchResponse,
} from "@/api/generated";
import {
  addSymbolMutation,
  setProductMatchMutation,
  suggestListingsOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { RadioCard, RadioGroup } from "@/components/ui/radio-group";
import { invalidateSymbols } from "@/features/marketdata/invalidate";
import { formatInteger } from "@/lib/format";
import { problemDetail } from "@/lib/problem";
import { cn } from "@/lib/utils";
import { Chip } from "./PreviewStep";
import { ProductName } from "./StepFooter";
import { blockersAt, isGone, matchTodo, plural } from "./labels";

const TINT: Record<ProductMatchResponse["state"], string> = {
  matched: "",
  ambiguous: "bg-status-warning-subtle",
  missing: "bg-status-error-subtle",
  "non-eur": "bg-status-error-subtle",
};

/** A badge and its sentence (.line). */
function Line({ badge, children }: { badge: ReactNode; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {badge}
      {children && <span className="text-small">{children}</span>}
    </div>
  );
}

function Listings({
  product,
  disabled,
  onChoose,
}: {
  product: ProductMatchResponse;
  disabled: boolean;
  onChoose: (symbolId: string) => void;
}) {
  return (
    <RadioGroup
      aria-label={`Listing for ${product.name}`}
      value={product.symbol_id ?? ""}
      onValueChange={onChoose}
      disabled={disabled}
      className="grid-cols-1 md:grid-cols-2"
    >
      {product.candidates.map((c) => (
        <RadioCard
          key={c.symbol_id}
          value={c.symbol_id}
          className="bg-card"
          title={
            <>
              {c.exchange_name} <span className="font-mono font-normal">{c.ticker}</span>
            </>
          }
          description={`${c.exchange} · ${c.currency} · ${c.name}`}
        />
      ))}
    </RadioGroup>
  );
}

function Suggested({
  listing,
  disabled,
  onAdd,
}: {
  listing: ListingResponse;
  disabled: boolean;
  onAdd: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button variant="outline" onClick={onAdd} disabled={disabled}>
        Add and match
      </Button>
      <span className="text-small text-muted-foreground">
        {`Found: ${listing.name}, ${listing.exchange_name}, `}
        <span className="font-mono">{listing.ticker}</span>
        {`, ${listing.currency}`}
      </span>
    </div>
  );
}

/** The state body of one product, in the design's own words (each reason shown once). */
function ProductState({
  product,
  suggestion,
  addError,
  addedNow,
  disabled,
  onChoose,
  onAdd,
  onUploadAnother,
}: {
  product: ProductMatchResponse;
  suggestion: ListingSuggestionResponse | undefined;
  addError: string | undefined;
  addedNow: boolean;
  disabled: boolean;
  onChoose: (symbolId: string) => void;
  onAdd: (listing: ListingResponse) => void;
  onUploadAnother: () => void;
}) {
  const several = product.candidates.length > 1;
  if (product.state === "matched") {
    const listing = product.listing;
    return (
      <div className="flex flex-col gap-3">
        {!several && (
          <Line
            badge={
              <Badge variant="success">
                <Check aria-hidden="true" />
                Matched
              </Badge>
            }
          >
            {listing && (
              <>
                <b className="font-semibold">{listing.exchange_name}</b>{" "}
                <span className="font-mono">{listing.ticker}</span>
                {` · ${product.currency}`}
              </>
            )}
            {addedNow && (
              <Badge variant="info" className="ml-2">
                Symbol added just now
              </Badge>
            )}
          </Line>
        )}
        {several && (
          <>
            <Line badge={<Badge variant="success">Listing chosen</Badge>}>
              <span className="text-muted-foreground">
                {`${formatInteger(product.candidates.length)} listings exist for this ISIN.`}
              </span>
            </Line>
            <Listings product={product} disabled={disabled} onChoose={onChoose} />
          </>
        )}
      </div>
    );
  }
  if (product.state === "ambiguous") {
    return (
      <div className="flex flex-col gap-3">
        <Line
          badge={
            <Badge variant="warning">
              <AlertTriangle aria-hidden="true" />
              {several ? "Several listings found" : "Exchange differs"}
            </Badge>
          }
        >
          <span className="text-status-warning-text">
            {several
              ? "The file does not say which exchange you traded on. Choose the listing you hold."
              : `Your file names exchange ${product.exchange_code}; the listing you track is on another exchange. Choose it to use it.`}
          </span>
        </Line>
        <Listings product={product} disabled={disabled} onChoose={onChoose} />
      </div>
    );
  }
  if (product.state === "missing") {
    const listing = suggestion?.suggestion;
    return (
      <div className="flex flex-col gap-3">
        <Line
          badge={
            <Badge variant="error">
              <AlertCircle aria-hidden="true" />
              No symbol found
            </Badge>
          }
        >
          <span className="text-status-error-text">
            No symbol with this ISIN is in your app yet. Search for it and add it.
          </span>
        </Line>
        {listing ? (
          <Suggested listing={listing} disabled={disabled} onAdd={() => onAdd(listing)} />
        ) : (
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="outline" asChild>
              <Link to="/symbols" search={{ q: product.isin }} target="_blank">
                <Search aria-hidden="true" />
                Search and add symbol
              </Link>
            </Button>
            <span className="text-small text-muted-foreground">
              Searches by ISIN <span className="font-mono">{product.isin}</span>
            </span>
          </div>
        )}
        {!listing && suggestion?.reason && (
          <p className="text-small text-muted-foreground">{suggestion.reason}</p>
        )}
        {addError && (
          <p role="alert" className="text-small text-status-error-text">
            {addError}
          </p>
        )}
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-3">
      <Line
        badge={
          <Badge variant="error">
            <X aria-hidden="true" />
            Non-EUR (blocking)
          </Badge>
        }
      >
        <span className="text-status-error-text">
          {`This product trades in ${product.currency}. Only EUR products can be imported.`}
        </span>
      </Line>
      <p className="text-small text-muted-foreground">
        Remove its rows from the file and upload it again.
      </p>
      <div>
        <Button variant="outline" size="sm" onClick={onUploadAnother}>
          Upload a different file
        </Button>
      </div>
    </div>
  );
}

function MatchChips({ preview }: { preview: ImportPreviewResponse }) {
  const c = preview.match_counts;
  if (c.unresolved === 0) {
    return <Chip n={c.matched} label={`of ${formatInteger(c.total)} matched`} variant="success" />;
  }
  return (
    <>
      {c.matched > 0 && <Chip n={c.matched} label="matched" variant="success" />}
      {c.ambiguous > 0 && <Chip n={c.ambiguous} label="choose listing" variant="warning" />}
      {c.missing > 0 && <Chip n={c.missing} label="missing symbol" variant="error" />}
      {c.non_eur > 0 && <Chip n={c.non_eur} label="non-EUR" variant="error" />}
    </>
  );
}

/**
 * Step 3: each product as a two-column row with its state; the owner picks a listing, adds the
 * listing the API suggests for a missing one, or searches for it. Reasons that are not about one
 * product (a row's money outside EUR) are listed once in the alert.
 */
export function MatchStep({
  preview,
  onPreview,
  onGone,
  onRefresh,
  refreshing,
  onUploadAnother,
  footer,
}: {
  preview: ImportPreviewResponse;
  onPreview: (preview: ImportPreviewResponse) => void;
  onGone: () => void;
  onRefresh: () => void;
  refreshing: boolean;
  onUploadAnother: () => void;
  footer: ReactNode;
}) {
  const choose = useMutation({
    ...setProductMatchMutation(),
    onSuccess: onPreview,
    onError: (error) => {
      if (isGone(error)) onGone();
    },
  });
  const missing = preview.products.some((p) => p.state === "missing");
  const suggestions = useQuery({
    ...suggestListingsOptions({ path: { import_id: preview.id } }),
    enabled: missing,
    staleTime: Infinity,
    retry: false,
  });
  const suggestionsGone = suggestions.isError && isGone(suggestions.error);
  useEffect(() => {
    if (suggestionsGone) onGone();
  }, [suggestionsGone, onGone]);
  const byKey = new Map((suggestions.data?.products ?? []).map((s) => [s.key, s]));
  const addable = preview.products.flatMap((p) => {
    const listing = p.state === "missing" ? byKey.get(p.key)?.suggestion : null;
    return listing ? [{ key: p.key, listing }] : [];
  });
  const queryClient = useQueryClient();
  const add = useMutation(addSymbolMutation());
  const [adding, setAdding] = useState(false);
  const [addErrors, setAddErrors] = useState<Record<string, string>>({});
  const [added, setAdded] = useState<ReadonlySet<string>>(new Set());
  /** Adds each listing in turn; an error stays on its product and the others go on. */
  const addListings = async (items: { key: string; listing: ListingResponse }[]) => {
    setAdding(true);
    const errors: Record<string, string> = {};
    const done: string[] = [];
    for (const { key, listing } of items) {
      try {
        await add.mutateAsync({
          body: { isin: listing.isin, exchange: listing.exchange, ticker: listing.ticker },
        });
        done.push(key);
      } catch (error) {
        errors[key] = problemDetail(error);
      }
    }
    setAddErrors((previous) => {
      const next = { ...previous };
      for (const { key } of items) delete next[key];
      return { ...next, ...errors };
    });
    setAdded((previous) => new Set([...previous, ...done]));
    setAdding(false);
    void invalidateSymbols(queryClient);
    onRefresh();
  };
  const busy = choose.isPending || adding;
  const blockers = blockersAt(preview, 2);
  const others = blockers.filter((b) => b.product_key === null);
  const unresolved = preview.match_counts.unresolved;

  return (
    <Card aria-labelledby="match-heading">
      <CardHeader actions={<MatchChips preview={preview} />}>
        <CardTitle id="match-heading">Match products to symbols</CardTitle>
        <CardDescription>
          Each product is matched by ISIN and exchange, so the right listing is used for prices and
          targets.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {blockers.length > 0 ? (
          <Alert
            tone="error"
            title={
              unresolved > 0
                ? `${plural(unresolved, "product needs", "products need")} attention`
                : `${plural(others.length, "row needs", "rows need")} attention`
            }
            action={
              <Button
                variant="outline"
                size="sm"
                className="bg-card"
                onClick={onRefresh}
                disabled={refreshing}
              >
                Check again
              </Button>
            }
          >
            {unresolved > 0 && <p>{matchTodo(preview.match_counts)}</p>}
            {others.length > 0 && (
              <ul className="mt-1 list-disc pl-5">
                {others.map((b) => (
                  <li key={b.reason}>{b.reason}</li>
                ))}
              </ul>
            )}
          </Alert>
        ) : (
          <Alert tone="success" title="Every product is matched">
            Check the exchange of each product. You can change a listing until you confirm.
          </Alert>
        )}
        <ul className="overflow-hidden rounded-lg border border-border">
          {preview.products.map((p) => (
            <li
              key={p.key}
              data-state={p.state}
              className={cn(
                "grid grid-cols-[minmax(0,340px)_minmax(0,1fr)] gap-6 border-b border-border px-5 py-4 last:border-b-0",
                TINT[p.state],
              )}
            >
              <div className="flex flex-col gap-1">
                <ProductName name={p.name} isin={p.isin} />
                <span className="text-xs text-muted-foreground">
                  {plural(p.transaction_count, "transaction", "transactions")}
                </span>
              </div>
              <ProductState
                product={p}
                suggestion={byKey.get(p.key)}
                addError={addErrors[p.key]}
                addedNow={added.has(p.key)}
                disabled={busy}
                onAdd={(listing) => void addListings([{ key: p.key, listing }])}
                onUploadAnother={onUploadAnother}
                onChoose={(symbolId) =>
                  choose.mutate({
                    path: { import_id: preview.id, product_key: p.key },
                    body: { symbol_id: symbolId },
                  })
                }
              />
            </li>
          ))}
        </ul>
        {addable.length >= 2 && (
          <div>
            <Button variant="outline" onClick={() => void addListings(addable)} disabled={busy}>
              Add all
            </Button>
          </div>
        )}
        {choose.isError && !isGone(choose.error) && (
          <Alert tone="error">{problemDetail(choose.error)}</Alert>
        )}
      </CardContent>
      {footer}
    </Card>
  );
}
