export class FrontendMonitor {
  private static instance: FrontendMonitor;
  private performanceMetrics: Map<string, number> = new Map();
  private errorCount: number = 0;

  static getInstance(): FrontendMonitor {
    if (!FrontendMonitor.instance) {
      FrontendMonitor.instance = new FrontendMonitor();
    }
    return FrontendMonitor.instance;
  }

  trackPageView(page: string) {
    if (typeof window !== 'undefined' && (window as any).gtag) {
      (window as any).gtag('config', 'GA_MEASUREMENT_ID', {
        page_title: page,
        page_location: window.location.href
      });
    }
  }

  trackPerformance(metricName: string, value: number) {
    this.performanceMetrics.set(metricName, value);
    
    // Send to analytics
    if (typeof window !== 'undefined' && (window as any).gtag) {
      (window as any).gtag('event', 'performance_metric', {
        event_category: 'Performance',
        event_label: metricName,
        value: Math.round(value),
      });
    }
  }

  trackError(error: Error, context?: any) {
    this.errorCount++;
    
    console.error('Application Error:', error, context);
    
    // Send to error tracking service
    if (typeof window !== 'undefined' && (window as any).gtag) {
      (window as any).gtag('event', 'exception', {
        description: error.message,
        fatal: true,
        context: JSON.stringify(context)
      });
    }
  }

  trackWasmPerformance(operation: string, duration: number) {
    this.trackPerformance(`wasm_${operation}`, duration);
  }

  trackApiCall(endpoint: string, duration: number, status: number) {
    this.trackPerformance(`api_${endpoint}`, duration);
    
    if (status >= 400) {
      this.trackError(new Error(`API Error: ${endpoint}`), { status, duration });
    }
  }

  getMetrics() {
    return {
      errorCount: this.errorCount,
      performanceMetrics: Object.fromEntries(this.performanceMetrics),
    };
  }
}

export const frontendMonitor = FrontendMonitor.getInstance();

// React Performance Hook
export const usePerformance = () => {
  const trackMetric = (name: string, value: number) => {
    frontendMonitor.trackPerformance(name, value);
  };

  const trackError = (error: Error, context?: any) => {
    frontendMonitor.trackError(error, context);
  };

  return { trackMetric, trackError };
};

// Web Vitals
export const reportWebVitals = (metric: any) => {
  const { name, value } = metric;
  frontendMonitor.trackPerformance(name, value);
};