import type { Content, Program } from "../types";
import RoutinesEditor from "./RoutinesEditor";

export default function LogicTab({ program, onChange, onAsk }: { program: Program; onChange: (c: Content) => void; onAsk: (target?: string) => void }) {
  return (
    <RoutinesEditor vendor={program.vendor} routines={program.content.routines} aois={program.content.aois}
      onChange={(routines) => onChange({ ...program.content, routines })} onAsk={onAsk} simTags={program.content.tags} />
  );
}
