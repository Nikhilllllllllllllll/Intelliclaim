import React from 'react';
import { AlertOctagon, RotateCcw } from 'lucide-react';

export class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    if (import.meta.env.DEV) {
      console.error("IntelliClaim UI Error Caught:", error, errorInfo);
    }
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null });
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="bg-[#FDF2F2] border border-[#F9C6C7] rounded-2xl p-6 text-center m-2 shadow-sm">
          <div className="h-10 w-10 bg-[#FEE2E2] text-[#D9383A] rounded-full flex items-center justify-center mx-auto mb-3">
            <AlertOctagon className="h-5 w-5 stroke-[2.2]" />
          </div>
          <h3 className="font-serif font-bold text-base text-[#141414] mb-1">
            {this.props.title || "Interface Component Encountered an Issue"}
          </h3>
          <p className="text-xs text-slate-600 mb-4 font-sans max-w-sm mx-auto leading-relaxed">
            {import.meta.env.DEV && this.state.error?.message
              ? this.state.error.message
              : "Something went wrong while displaying this section. Please click Reset Section below to try again."}
          </p>
          <button
            onClick={this.handleReset}
            className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-white hover:bg-[#FAF8F4] border border-[#DCD6C9] text-xs font-bold text-[#141414] shadow-sm transition-all cursor-pointer font-sans"
          >
            <RotateCcw className="h-3.5 w-3.5 text-[#4F50FF]" />
            <span>Reset Section</span>
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
