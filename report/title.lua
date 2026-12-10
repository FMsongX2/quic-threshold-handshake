-- Sets the first page like a paper: a centered title block and an abstract.
-- The first level-1 heading is the title and a bold paragraph under it is the
-- subtitle. The metadata `authors` and `affiliation`, when given, are printed
-- under them. The paragraphs under the heading "Abstract" form the abstract.
-- The entries under the heading "References" get a hanging indent.

local function quoted(text)
  return '"' .. text:gsub("\\", "\\\\"):gsub('"', '\\"') .. '"'
end

local function is_subtitle(block)
  return block ~= nil and block.t == "Para" and #block.content == 1 and block.content[1].t == "Strong"
end

local function line(size, text, below, weight)
  local style = weight and ', weight: "' .. weight .. '"' or ""
  return string.format("  #block(below: %s, text(size: %s%s, hyphenate: false, %s))", below, size, style, quoted(text))
end

function Pandoc(doc)
  local authors = doc.meta.authors and pandoc.utils.stringify(doc.meta.authors) or ""
  local affiliation = doc.meta.affiliation and pandoc.utils.stringify(doc.meta.affiliation) or ""
  local out = {}
  local i = 1
  while i <= #doc.blocks do
    local block = doc.blocks[i]
    if block.t == "Header" and block.level == 1 then
      local lines = { "#align(center)[" }
      local subtitle = is_subtitle(doc.blocks[i + 1]) and pandoc.utils.stringify(doc.blocks[i + 1]) or nil
      lines[#lines + 1] = line("17pt", pandoc.utils.stringify(block), subtitle and "0.9em" or "1.6em", "bold")
      if subtitle then
        lines[#lines + 1] = line("12pt", subtitle, "1.6em")
        i = i + 1
      end
      if authors ~= "" then
        lines[#lines + 1] = line("10.5pt", authors, affiliation ~= "" and "0.6em" or "1.6em")
      end
      if authors ~= "" and affiliation ~= "" then
        lines[#lines + 1] = line("9.5pt", affiliation, "1.6em")
      end
      lines[#lines + 1] = "]"
      out[#out + 1] = pandoc.RawBlock("typst", table.concat(lines, "\n"))
      i = i + 1
    elseif block.t == "Header" and pandoc.utils.stringify(block) == "Abstract" then
      out[#out + 1] = pandoc.RawBlock("typst",
        '#align(center, block(below: 0.8em, text(weight: "bold", "Abstract")))\n'
          .. "#pad(x: 2.4em, bottom: 0.8em)[#set text(size: 9.5pt)")
      i = i + 1
      while i <= #doc.blocks and doc.blocks[i].t ~= "Header" do
        out[#out + 1] = doc.blocks[i]
        i = i + 1
      end
      out[#out + 1] = pandoc.RawBlock("typst", "]")
    elseif block.t == "Header" and pandoc.utils.stringify(block) == "References" then
      out[#out + 1] = block
      out[#out + 1] = pandoc.RawBlock("typst",
        "#[#set par(first-line-indent: 0pt, hanging-indent: 1.7em, spacing: 0.6em)\n#set text(size: 9pt)")
      i = i + 1
      while i <= #doc.blocks and doc.blocks[i].t ~= "Header" do
        out[#out + 1] = doc.blocks[i]
        i = i + 1
      end
      out[#out + 1] = pandoc.RawBlock("typst", "]")
    else
      out[#out + 1] = block
      i = i + 1
    end
  end
  doc.blocks = out
  return doc
end
