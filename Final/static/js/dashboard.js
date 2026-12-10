document.addEventListener("DOMContentLoaded", () => {
  const namespace = "http://www.w3.org/2000/svg";
  const makeSvgElement = (name, attributes = {}) => {
    const element = document.createElementNS(namespace, name);
    Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, value));
    return element;
  };
  const addText = (svg, x, y, value, anchor = "middle") => {
    const text = makeSvgElement("text", {
      x,
      y,
      "text-anchor": anchor,
      fill: "#71807c",
      "font-size": "12",
      "font-family": "Inter, sans-serif"
    });
    text.textContent = value;
    svg.append(text);
  };
  const loadData = (id) => {
    const element = document.getElementById(id);
    return element ? JSON.parse(element.textContent) : null;
  };
  const shortDate = (value) => /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? `${value.slice(8, 10)}/${value.slice(5, 7)}`
    : value;
  const makeChart = (container) => {
    const svg = makeSvgElement("svg", {
      viewBox: "0 0 640 260",
      "aria-hidden": "true",
      class: "chart-svg"
    });
    if (container instanceof HTMLCanvasElement) {
      container.replaceWith(svg);
    } else {
      container.replaceChildren(svg);
    }
    return svg;
  };

  const barContainer = document.getElementById("appointments-chart");
  const barData = loadData("chart-data");
  if (barContainer && barData) {
    const svg = makeChart(barContainer);
    const left = 42;
    const top = 14;
    const width = 580;
    const height = 190;
    const max = Math.max(1, ...barData.values);
    const step = width / Math.max(1, barData.values.length);

    for (let tick = 0; tick <= 4; tick += 1) {
      const y = top + height - (height * tick) / 4;
      svg.append(makeSvgElement("line", {
        x1: left, y1: y, x2: left + width, y2: y,
        stroke: "#e5ecea", "stroke-width": "1"
      }));
      addText(svg, left - 8, y + 4, String(Math.round((max * tick) / 4)), "end");
    }

    barData.values.forEach((value, index) => {
      const barHeight = (value / max) * height;
      const x = left + index * step + step * 0.2;
      const bar = makeSvgElement("rect", {
        x, y: top + height - barHeight, width: Math.max(2, step * 0.6),
        height: barHeight, rx: "5", fill: "#27877d"
      });
      const title = makeSvgElement("title");
      title.textContent = `${barData.labels[index]}: ${value}`;
      bar.append(title);
      svg.append(bar);
      addText(svg, x + step * 0.3, Math.max(top + 10, top + height - barHeight - 8), String(value));
      addText(svg, x + step * 0.3, top + height + 20, barData.labels[index]);
    });
  }

  const lineContainer = document.getElementById("appointments-trend");
  const lineData = loadData("trend-data");
  if (lineContainer && lineData) {
    const svg = makeChart(lineContainer);
    const left = 42;
    const top = 14;
    const width = 580;
    const height = 190;
    const max = Math.max(1, ...lineData.values);
    const points = lineData.values.map((value, index) => ({
      x: left + (lineData.values.length === 1 ? width / 2 : (index * width) / (lineData.values.length - 1)),
      y: top + height - (value / max) * height,
      value,
      label: lineData.labels[index]
    }));

    for (let tick = 0; tick <= 4; tick += 1) {
      const y = top + height - (height * tick) / 4;
      svg.append(makeSvgElement("line", {
        x1: left, y1: y, x2: left + width, y2: y,
        stroke: "#e5ecea", "stroke-width": "1"
      }));
      addText(svg, left - 8, y + 4, String(Math.round((max * tick) / 4)), "end");
    }

    const line = makeSvgElement("polyline", {
      points: points.map((point) => `${point.x},${point.y}`).join(" "),
      fill: "none", stroke: "#0f766e", "stroke-width": "3",
      "stroke-linecap": "round", "stroke-linejoin": "round"
    });
    svg.append(line);
    points.forEach((point) => {
      const circle = makeSvgElement("circle", {
        cx: point.x, cy: point.y, r: "4", fill: "#fff",
        stroke: "#0f766e", "stroke-width": "2"
      });
      const title = makeSvgElement("title");
      title.textContent = `${point.label}: ${point.value}`;
      circle.append(title);
      svg.append(circle);
      addText(svg, point.x, Math.max(top + 10, point.y - 11), String(point.value));
      addText(svg, point.x, top + height + 20, shortDate(point.label));
    });
  }
});
