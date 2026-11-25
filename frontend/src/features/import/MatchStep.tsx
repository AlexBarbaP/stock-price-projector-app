import { useMutation } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { ImportPreviewResponse, ProductMatchResponse } from "@/api/generated";
import { setProductMatchMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { problemDetail } from "@/lib/problem";
import { isGone } from "./labels";

function Product({
  product,
  disabled,
  onChoose,
}: {
  product: ProductMatchResponse;
  disabled: boolean;
  onChoose: (symbolId: string) => void;
}) {
  const chosen = product.candidates.find((c) => c.symbol_id === product.symbol_id);
  return (
    <li className="space-y-2 rounded-md border bg-card p-3 text-sm">
      <p className="font-medium">{product.name}</p>
      <p className="text-xs text-muted-foreground">
        {product.isin} · broker exchange {product.exchange_code} · {product.currency}
      </p>
      {product.state === "matched" && <p>{`Matched${chosen ? `: ${chosen.exchange}` : ""}`}</p>}
      {product.state === "ambiguous" && (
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
      {product.state === "missing" && (
        <Link to="/symbols" target="_blank" className="underline">
          Search and add symbol
        </Link>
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

/** Step 3: each product with its state; the owner picks a listing when it is ambiguous. */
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
  const blocked = preview.products.some((p) => p.state !== "matched");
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
            disabled={choose.isPending}
            onChoose={(symbolId) =>
              choose.mutate({
                path: { import_id: preview.id, product_key: p.key },
                body: { symbol_id: symbolId },
              })
            }
          />
        ))}
      </ul>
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
