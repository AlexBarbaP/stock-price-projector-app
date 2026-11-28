import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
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
import { Button } from "@/components/ui/button";
import { invalidateSymbols } from "@/features/marketdata/invalidate";
import { problemDetail } from "@/lib/problem";
import { isGone } from "./labels";

function Suggestion({
  listing,
  disabled,
  onAdd,
}: {
  listing: ListingResponse;
  disabled: boolean;
  onAdd: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <p>{`Found: ${listing.name}, ${listing.exchange}, ${listing.ticker}, ${listing.currency}`}</p>
      <Button variant="outline" onClick={onAdd} disabled={disabled}>
        Add and match
      </Button>
    </div>
  );
}

function Product({
  product,
  suggestion,
  addError,
  disabled,
  onChoose,
  onAdd,
}: {
  product: ProductMatchResponse;
  suggestion: ListingSuggestionResponse | undefined;
  addError: string | undefined;
  disabled: boolean;
  onChoose: (symbolId: string) => void;
  onAdd: (listing: ListingResponse) => void;
}) {
  const listing = product.state === "missing" ? suggestion?.suggestion : null;
  const chosen = product.candidates.find((c) => c.symbol_id === product.symbol_id);
  return (
    <li className="space-y-2 rounded-md border bg-card p-3 text-sm">
      <p className="font-medium">{product.name}</p>
      <p className="text-xs text-muted-foreground">
        {product.isin} · broker exchange {product.exchange_code} · {product.currency}
      </p>
      {product.state === "matched" && (
        <p>{`Matched${chosen ? `: ${chosen.exchange} (${chosen.ticker})` : ""}`}</p>
      )}
      {(product.state === "ambiguous" ||
        (product.state === "matched" && product.candidates.length > 1)) && (
        <fieldset className="space-y-1">
          <legend className="text-sm">Choose the listing for {product.name}</legend>
          {product.candidates.map((c) => (
            <label key={c.symbol_id} className="flex items-center gap-2">
              <input
                type="radio"
                name={product.key}
                checked={product.symbol_id === c.symbol_id}
                disabled={disabled}
                onChange={() => onChoose(c.symbol_id)}
              />
              {`${c.name} on ${c.exchange} (${c.ticker})`}
            </label>
          ))}
        </fieldset>
      )}
      {listing && <Suggestion listing={listing} disabled={disabled} onAdd={() => onAdd(listing)} />}
      {product.state === "missing" && !listing && (
        <Link to="/symbols" target="_blank" className="underline">
          Search and add symbol
        </Link>
      )}
      {product.state === "missing" && !listing && suggestion?.reason && (
        <p className="text-muted-foreground">{suggestion.reason}</p>
      )}
      {product.state === "missing" && addError && (
        <p role="alert" className="text-destructive">
          {addError}
        </p>
      )}
      {product.state === "non-eur" && (
        <p className="font-medium">This product blocks the import.</p>
      )}
      {product.state !== "matched" && product.reason && (
        <p className="text-muted-foreground">{product.reason}</p>
      )}
    </li>
  );
}

/** Step 3: each product with its state; the owner picks a listing when it is ambiguous, and adds
 * the listing the API suggests for a missing one. */
export function MatchStep({
  preview,
  onPreview,
  onGone,
  onRefresh,
  refreshing,
}: {
  preview: ImportPreviewResponse;
  onPreview: (preview: ImportPreviewResponse) => void;
  onGone: () => void;
  onRefresh: () => void;
  refreshing: boolean;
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
  /** Adds each listing in turn; an error stays on its product and the others go on. */
  const addListings = async (items: { key: string; listing: ListingResponse }[]) => {
    setAdding(true);
    const errors: Record<string, string> = {};
    for (const { key, listing } of items) {
      try {
        await add.mutateAsync({
          body: { isin: listing.isin, exchange: listing.exchange, ticker: listing.ticker },
        });
      } catch (error) {
        errors[key] = problemDetail(error);
      }
    }
    setAddErrors((previous) => {
      const next = { ...previous };
      for (const { key } of items) delete next[key];
      return { ...next, ...errors };
    });
    setAdding(false);
    void invalidateSymbols(queryClient);
    onRefresh();
  };
  const busy = choose.isPending || adding;
  const blocked = !preview.can_confirm;
  return (
    <section aria-labelledby="match-heading" className="space-y-4">
      <h2 id="match-heading" className="text-lg font-semibold">
        Match
      </h2>
      <ul className="space-y-2">
        {preview.products.map((p) => (
          <Product
            key={p.key}
            product={p}
            suggestion={byKey.get(p.key)}
            addError={addErrors[p.key]}
            disabled={busy}
            onAdd={(listing) => void addListings([{ key: p.key, listing }])}
            onChoose={(symbolId) =>
              choose.mutate({
                path: { import_id: preview.id, product_key: p.key },
                body: { symbol_id: symbolId },
              })
            }
          />
        ))}
      </ul>
      {addable.length >= 2 && (
        <Button onClick={() => void addListings(addable)} disabled={busy}>
          Add all
        </Button>
      )}
      {choose.isError && (
        <p role="alert" className="text-sm text-destructive">
          {problemDetail(choose.error)}
        </p>
      )}
      {blocked &&
        preview.reasons.map((r) => (
          <p key={r} className="text-sm">
            {r}
          </p>
        ))}
      <Button variant="outline" onClick={onRefresh} disabled={refreshing}>
        Check again
      </Button>
    </section>
  );
}
