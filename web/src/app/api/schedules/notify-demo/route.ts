import { handleSchedule } from "@vercel/schedules";
import { notifyPendingDemoRequests } from "@/lib/notifications";

export const POST = handleSchedule(async (metadata) => {
  const res = await notifyPendingDemoRequests();
  console.log(
    `[schedule:${metadata.name}] exec=${metadata.executionId} checked=${res.checked} notified=${res.notified}`
  );
});
