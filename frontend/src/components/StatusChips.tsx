import type { AlertStatus, Verdict, WorkOrderStatus } from "../api/types";
import { ALERT_STATUS_TEXT, VERDICT_SHORT, WO_STATUS_TEXT } from "../lib/words";
import { Chip, type Tone } from "./Chip";

const ALERT_TONE: Record<AlertStatus, Tone> = { open: "alarm", diagnosed: "watch", closed: "neutral" };
const VERDICT_TONE: Record<Verdict, Tone> = { supported: "ok", partial: "watch", abstain: "alarm" };
const WO_TONE: Record<WorkOrderStatus, Tone> = { pending_approval: "watch", approved: "ok", rejected: "neutral" };

export const AlertStatusChip = ({ status }: { status: AlertStatus }) => <Chip tone={ALERT_TONE[status]} dot>{ALERT_STATUS_TEXT[status]}</Chip>;
export const VerdictChip = ({ verdict }: { verdict: Verdict | null | undefined }) =>
  verdict ? <Chip tone={VERDICT_TONE[verdict]}>{VERDICT_SHORT[verdict]}</Chip> : <span className="muted">Not diagnosed</span>;
export const WorkOrderChip = ({ status }: { status: WorkOrderStatus | null | undefined }) =>
  status ? <Chip tone={WO_TONE[status]}>{WO_STATUS_TEXT[status]}</Chip> : <span className="muted">None</span>;
