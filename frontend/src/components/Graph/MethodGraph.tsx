import { useEffect, useState, useRef } from 'react';
import { papersApi } from '../../api/papers';
import type { GraphData } from '../../types';
import { GitGraph } from 'lucide-react';

interface MethodGraphProps {
  paperId: string;
}

export default function MethodGraph({ paperId }: MethodGraphProps) {
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(true);
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    papersApi.get(paperId)
      .then((data) => {
        if (data.full_text) {
          // 简单方法提取
          const methodPatterns = /\b([A-Z]{2,}(?:-[A-Z]+\d*)?)\b/g;
          const matches = [...new Set(data.full_text.match(methodPatterns) || [])]
            .slice(0, 15);

          if (matches.length > 0) {
            const nodes = matches.map((name, i) => ({
              id: name,
              label: name,
              type: 'abbreviation',
              size: 20 + (matches.length - i) * 3,
            }));
            const edges: GraphData['edges'] = [];
            for (let i = 0; i < nodes.length - 1; i++) {
              if (Math.random() > 0.4) {
                edges.push({
                  source: nodes[i].id,
                  target: nodes[i + 1].id,
                  relation: 'related',
                });
              }
            }
            setGraphData({ nodes, edges });
          }
        }
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, [paperId]);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="animate-spin w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  if (!graphData || graphData.nodes.length === 0) {
    return (
      <div className="flex-1 flex items-center justify-center text-gray-400 text-sm">
        <div className="text-center">
          <GitGraph size={32} className="mx-auto mb-2 opacity-30" />
          <p>未检测到方法/模型</p>
        </div>
      </div>
    );
  }

  const width = 340;
  const height = 500;
  const nodes = graphData.nodes;
  const rowHeight = height / (nodes.length + 1);

  return (
    <div className="flex-1 flex flex-col min-h-0">
      <div className="px-3 py-2 border-b">
        <h3 className="text-sm font-medium">方法图谱</h3>
      </div>
      <div className="flex-1 overflow-auto">
        <svg ref={svgRef} width={width} height={Math.max(height, nodes.length * 40)} className="mx-auto">
          {nodes.map((node, i) => {
            const y = (i + 1) * rowHeight;
            const x = width / 2;
            return (
              <g key={node.id}>
                <circle
                  cx={x}
                  cy={y}
                  r={Math.min(node.size / 2, 20)}
                  fill="#3b82f6"
                  opacity={0.8}
                />
                <text
                  x={x}
                  y={y + 4}
                  textAnchor="middle"
                  fill="white"
                  fontSize="10"
                  fontWeight="bold"
                >
                  {node.label}
                </text>
                {/* 连线 */}
                {i < nodes.length - 1 && (
                  <line
                    x1={x}
                    y1={y + Math.min(node.size / 2, 20)}
                    x2={x}
                    y2={(i + 2) * rowHeight - Math.min(nodes[i + 1]?.size || 20, 20) / 2}
                    stroke="#d1d5db"
                    strokeWidth={1}
                    markerEnd="url(#arrow)"
                  />
                )}
              </g>
            );
          })}
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX={5} refY={5} markerWidth={6} markerHeight={6} orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#d1d5db" />
            </marker>
          </defs>
        </svg>
      </div>
    </div>
  );
}