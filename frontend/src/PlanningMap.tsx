import { useEffect, useRef, useState } from 'react';
import type { Block } from './types';

export function PlanningMap({ blocks, selected, onSelect, funded, trees, radius, metric = 'Investment priority', revision = '0' }: {
  blocks: Block[]; selected: string; onSelect: (id: string) => void; funded?: string[]; metric?: string; revision?: string;
  trees?: number[][]; radius?: number;
}) {
  const frame = useRef<HTMLIFrameElement>(null);
  const selectRef = useRef(onSelect);
  const blocksRef = useRef(blocks);
  const [failed, setFailed] = useState(false);
  selectRef.current = onSelect;
  blocksRef.current = blocks;
  const sendState = () => frame.current?.contentWindow?.postMessage(
    { type: 'sitewise:state', state: { selected, metric, funded: funded ?? null, trees: trees ?? [], radius } }, window.location.origin
  );
  const sendRef = useRef(sendState);
  sendRef.current = sendState;
  useEffect(() => {
    function receive(event: MessageEvent) {
      if (event.origin !== window.location.origin || event.source !== frame.current?.contentWindow) return;
      if (event.data?.type === 'sitewise:ready') sendRef.current();
      if (event.data?.type === 'sitewise:select' && blocksRef.current.some(b => b.id === event.data.id)) {
        selectRef.current(event.data.id);
      }
    }
    window.addEventListener('message', receive);
    return () => window.removeEventListener('message', receive);
  }, []);
  useEffect(() => { sendRef.current(); }, [selected, metric, funded, trees, radius]);
  return <div className="map-canvas">
    {failed ? <div className="empty">Map unavailable. Select a block using the inspector.</div> :
      <iframe ref={frame} title="Interactive planning block map" src={'/api/map?revision=' + encodeURIComponent(revision)}
        onLoad={sendState} onError={() => setFailed(true)}/>}
  </div>;
}
