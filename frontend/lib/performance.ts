export class PerformanceMonitor {
  private marks: Map<string, number> = new Map();
  private measures: Map<string, number> = new Map();

  mark(name: string) {
    if (typeof performance !== 'undefined') {
      this.marks.set(name, performance.now());
    }
  }

  measure(name: string, startMark: string, endMark: string) {
    if (typeof performance !== 'undefined') {
      const start = this.marks.get(startMark);
      const end = this.marks.get(endMark);
      
      if (start && end) {
        const duration = end - start;
        this.measures.set(name, duration);
        console.log(`⏱️ ${name}: ${duration.toFixed(2)}ms`);
        return duration;
      }
    }
    return 0;
  }

  getMeasures() {
    return Object.fromEntries(this.measures);
  }

  clear() {
    this.marks.clear();
    this.measures.clear();
  }
}

export const perfMonitor = new PerformanceMonitor();

// WASM-specific performance monitoring
export const monitorWasmPerformance = async <T>(
  operation: () => Promise<T>,
  operationName: string
): Promise<{ result: T; duration: number }> => {
  const start = performance.now();
  const result = await operation();
  const duration = performance.now() - start;
  
  console.log(`🚀 WASM ${operationName}: ${duration.toFixed(2)}ms`);
  
  // Send to analytics if available
  if (typeof window !== 'undefined' && (window as any).gtag) {
    (window as any).gtag('event', 'wasm_operation', {
      event_category: 'performance',
      event_label: operationName,
      value: Math.round(duration),
    });
  }
  
  return { result, duration };
};