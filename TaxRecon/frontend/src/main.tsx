import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import App from "./App";
import DemoPlaceholder from "./pages/DemoPlaceholder";
import Landing from "./pages/Landing";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<App />}>
          <Route index element={<Landing />} />
          <Route path="demo" element={<DemoPlaceholder />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>
);
