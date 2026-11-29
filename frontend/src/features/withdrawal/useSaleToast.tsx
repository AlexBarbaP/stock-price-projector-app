import { useNavigate } from "@tanstack/react-router";
import { showToast } from "@/components/ui/sonner";
import { formatShares } from "@/lib/format";

/**
 * WP-70: the one confirmation after a recorded sale, on the Plan page and the Dashboard tile alike.
 * It says what was saved and links to the wallet.
 */
export function useSaleToast(nameOf: (symbolId: string) => string) {
  const navigate = useNavigate();
  return (sale: { symbol_id: string; shares: string }, pending: boolean) =>
    showToast({
      tone: "success",
      closable: true,
      title: pending
        ? "Sale recorded. The plan will update shortly."
        : "Sale recorded. Plan updated.",
      description: (
        <>
          {formatShares(sale.shares)} × {nameOf(sale.symbol_id)} added to your wallet as a sell
          transaction.{" "}
          <a
            href="/wallet"
            className="mt-1 block text-primary underline underline-offset-2"
            onClick={(event) => {
              event.preventDefault();
              void navigate({ to: "/wallet" });
            }}
          >
            View in wallet
          </a>
        </>
      ),
    });
}
