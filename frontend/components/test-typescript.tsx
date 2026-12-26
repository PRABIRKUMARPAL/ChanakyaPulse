// This should show no TypeScript errors if config is correct
import React from 'react'

interface TestProps {
  message: string;
}

const TestComponent: React.FC<TestProps> = ({ message }) => {
  return <div>{message}</div>
}

export default TestComponent