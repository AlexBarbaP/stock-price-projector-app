import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { changePasswordMutation } from "@/api/generated/@tanstack/react-query.gen";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { showToast } from "@/components/ui/sonner";
import { problemMessages } from "@/lib/problem";
import { ActionRow, Fieldset, NothingSaved, SectionCard } from "./SettingsLayout";

/**
 * Settings → Account: change the password. Other browsers are signed out by the server. Undrawn
 * (W15): built like the drawn sections, one card, one fieldset, the action row.
 */
export function AccountSection() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [mismatch, setMismatch] = useState(false);
  const change = useMutation({
    ...changePasswordMutation(),
    onSuccess: () => {
      setCurrent("");
      setNext("");
      setConfirm("");
      showToast({
        tone: "success",
        title: "Password changed",
        description: "Every other browser is signed out.",
      });
    },
  });
  const api = problemMessages(change.error);
  // A 400 means the current password is wrong; any other problem belongs to the form.
  const wrongCurrent = change.error?.status === 400 ? api.form : undefined;
  const formError = wrongCurrent ? undefined : api.form;
  const fields = [wrongCurrent, api.fields.new_password, mismatch || undefined].filter(
    Boolean,
  ).length;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (next !== confirm) {
      change.reset();
      setMismatch(true);
      return;
    }
    setMismatch(false);
    change.mutate({ body: { current_password: current, new_password: next } });
  }

  return (
    <SectionCard
      id="account-settings"
      title="Account"
      description="Your password. Changing it signs you out in every other browser."
    >
      <form className="flex flex-col gap-6" onSubmit={submit} noValidate>
        <NothingSaved fields={fields} message={formError} />
        <Fieldset legend="Change password">
          <div className="grid grid-cols-12 gap-4">
            <div className="col-span-4">
              <FormField
                label="Current password"
                type="password"
                autoComplete="current-password"
                value={current}
                onChange={(e) => setCurrent(e.target.value)}
                error={wrongCurrent}
              />
            </div>
          </div>
          <div className="grid grid-cols-12 gap-4">
            <div className="col-span-4">
              <FormField
                label="New password"
                type="password"
                autoComplete="new-password"
                hint="At least 12 characters. No other rules."
                value={next}
                onChange={(e) => setNext(e.target.value)}
                error={api.fields.new_password}
              />
            </div>
            <div className="col-span-4">
              <FormField
                label="Confirm new password"
                type="password"
                autoComplete="new-password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                error={mismatch ? "Passwords don't match." : undefined}
              />
            </div>
          </div>
        </Fieldset>
        <ActionRow>
          <Button type="submit" disabled={change.isPending}>
            {change.isPending ? "Changing password…" : "Change password"}
          </Button>
        </ActionRow>
      </form>
    </SectionCard>
  );
}
