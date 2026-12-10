-- Keeps a figure or a table on one page with the caption paragraph under it.
-- A figure floats to the top or the bottom of a page, so that the text around
-- it fills the page; a table stays where it is written.

local function starts(block, word)
  if block == nil or block.t ~= "Para" then
    return false
  end
  local first = block.content[1]
  return first ~= nil and first.t == "Str" and first.text == word
end

local function is_image(block)
  return block.t == "Para" and #block.content == 1 and block.content[1].t == "Image"
end

local caption_style = "#set par(first-line-indent: 0pt)\n#set text(size: 9pt)"

local function wrap(out, open, block, caption, close)
  out[#out + 1] = pandoc.RawBlock("typst", open .. "\n" .. caption_style)
  out[#out + 1] = block
  out[#out + 1] = caption
  out[#out + 1] = pandoc.RawBlock("typst", close)
end

function Pandoc(doc)
  local out = {}
  local i = 1
  while i <= #doc.blocks do
    local block, caption = doc.blocks[i], doc.blocks[i + 1]
    if is_image(block) and starts(caption, "Figure") then
      wrap(out, "#place(auto, float: true, clearance: 1.4em, block(width: 100%)[#set align(left)", block, caption, "])")
      i = i + 2
    elseif block.t == "Table" and starts(caption, "Table") then
      wrap(out, "#block(breakable: false, width: 100%, above: 1.2em, below: 1.2em)[", block, caption, "]")
      i = i + 2
    else
      out[#out + 1] = block
      i = i + 1
    end
  end
  doc.blocks = out
  return doc
end
