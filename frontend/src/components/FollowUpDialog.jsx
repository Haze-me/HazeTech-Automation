import { useState } from "react";
import { api } from "../lib/api";
import { addDays, lagosToday } from "../lib/format";
import { useSave } from "../lib/hooks";
import { Button, Input, Modal, Textarea } from "./ui";

// Schedule a new follow-up (pass `lead`) or reschedule one (pass `followUp`).
export function ScheduleDialog({ lead, followUp, onClose }) {
  const today = lagosToday();
  const [date, setDate] = useState(followUp && followUp.due_date >= today ? followUp.due_date : addDays(today, 3));
  const [notes, setNotes] = useState(followUp?.notes || "");
  const name = followUp?.lead.business_name ?? lead.business_name;
  const save = useSave(
    () => followUp
      ? api.patch(`/follow-ups/${followUp.id}`, { due_date: date, notes })
      : api.post("/follow-ups", { lead_id: lead.id, due_date: date, notes }),
    { success: followUp ? "Follow-up updated" : "Follow-up scheduled", onSuccess: onClose },
  );
  return (
    <Modal title={`${followUp ? "Reschedule" : "Schedule"} follow-up: ${name}`} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <Input label="Follow-up date" type="date" min={today} required value={date} onChange={(e) => setDate(e.target.value)} />
        <Textarea label="Notes" maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending}>Save</Button>
        </div>
      </form>
    </Modal>
  );
}

export function CompleteDialog({ followUp, onClose }) {
  const [outcome, setOutcome] = useState("");
  const [next, setNext] = useState("");
  const save = useSave(
    () => api.post(`/follow-ups/${followUp.id}/complete`, { outcome, next_due_date: next || null }),
    { success: "Follow-up completed", onSuccess: onClose },
  );
  return (
    <Modal title={`Complete follow-up: ${followUp.lead.business_name}`} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <Textarea label="What happened?" maxLength={2000} value={outcome} onChange={(e) => setOutcome(e.target.value)} />
        <Input label="Schedule another follow-up (optional)" type="date" min={lagosToday()} value={next} onChange={(e) => setNext(e.target.value)} />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending}>Mark as completed</Button>
        </div>
      </form>
    </Modal>
  );
}
