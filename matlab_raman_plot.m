function result = matlab_raman_plot(dataFile, outputStem, options)
%MATLAB_RAMAN_PLOT Headless MATLAB renderer for carbon D/G Raman spectra.
%
%   matlab_raman_plot(dataFile)
%   matlab_raman_plot(dataFile, outputStem)
%   matlab_raman_plot(dataFile, outputStem, 'OutputDir', outDir, ...
%       'PythonExe', pythonExe, 'Force', false)
%
% The fit is always computed by matlab_fit_bridge.py, which calls the existing
% raman_fit.recipe_A and sig2 implementations.  MATLAB only renders the raw
% spectrum and the resulting I_D/I_G label.
%
% Outputs:
%   <stem>.tif  - 300 dpi, reference-calibrated 2470 x 2093 canvas
%   <stem>.fig  - editable MATLAB figure
%
% Existing outputs are rejected unless 'Force',true is explicitly supplied.

    arguments
        dataFile (1,1) string
        outputStem (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.PythonExe (1,1) string = "python"
        options.Force (1,1) logical = false
        options.XLim (1,2) double = [1000 2000]
        options.YLim (1,2) double = [NaN NaN]
        options.ColorIndex (1,1) double = 0
        options.StyleSpec (1,1) string = ""
    end

    here = fileparts(mfilename('fullpath'));
    dataFile = string(dataFile);
    if ~isfile(dataFile)
        error('ramanMatlab:DataNotFound', 'Data file not found: %s', dataFile);
    end

    if strlength(outputStem) == 0
        [~, outputStem] = fileparts(dataFile);
    else
        [~, outputStem] = fileparts(string(outputStem));
    end
    if strlength(outputStem) == 0 || any(outputStem == "/") || any(outputStem == "\")
        error('ramanMatlab:BadOutputStem', 'Output stem must be a plain file name.');
    end

    if strlength(options.OutputDir) == 0
        [outputDir, ~] = fileparts(dataFile);
        if strlength(outputDir) == 0
            outputDir = string(pwd);
        end
    else
        outputDir = string(options.OutputDir);
    end
    if ~exist(outputDir, 'dir')
        mkdir(outputDir);
    end

    tifPath = fullfile(outputDir, outputStem + ".tif");
    figPath = fullfile(outputDir, outputStem + ".fig");
    if ~options.Force && (isfile(tifPath) || isfile(figPath))
        error('ramanMatlab:OutputExists', ...
            'Refusing to overwrite existing output: %s (or %s). Use a new stem or explicit Force.', ...
            tifPath, figPath);
    end

    if strlength(options.StyleSpec) == 0
        stylePath = fullfile(here, 'matlab_style_spec.json');
    else
        stylePath = string(options.StyleSpec);
    end
    style = jsondecode(fileread(stylePath));

    sampleKey = "sample_" + strrep(char(outputStem), '-', '_');
    colorIndex = options.ColorIndex;
    if colorIndex == 0
        if isfield(style.sample_color_index, sampleKey)
            colorIndex = style.sample_color_index.(sampleKey);
        else
            colorIndex = 1;
        end
    end
    if colorIndex < 1 || colorIndex > size(style.line_palette, 1)
        error('ramanMatlab:BadColorIndex', 'ColorIndex must select a palette entry.');
    end
    lineRGB = style.line_palette(colorIndex, :) / 255.0;

    yLimits = [];
    if all(isnan(options.YLim))
        if isfield(style.sample_y_limits, sampleKey)
            yLimits = reshape(style.sample_y_limits.(sampleKey), 1, 2);
        end
    else
        yLimits = options.YLim;
    end

    bridgePath = fullfile(here, 'matlab_fit_bridge.py');
    fitCmd = sprintf('"%s" -X utf8 "%s" "%s"', ...
        char(options.PythonExe), char(bridgePath), char(dataFile));
    [fitStatus, fitOut] = system(fitCmd);
    if fitStatus ~= 0
        error('ramanMatlab:FitFailed', 'Python/SciPy fit failed:\n%s', fitOut);
    end
    fit = jsondecode(strtrim(fitOut));

    raw = readmatrix(dataFile, 'FileType', 'text', 'NumHeaderLines', 0);
    if isempty(raw) || size(raw, 2) < 2
        error('ramanMatlab:BadData', 'Expected at least two numeric columns.');
    end
    xy = raw(:, 1:2);
    xy = xy(all(isfinite(xy), 2), :);
    xy = sortrows(xy, 1);
    if size(xy, 1) < 2
        error('ramanMatlab:BadData', 'At least two finite data points are required.');
    end

    workingSizeIn = reshape(style.canvas_in, 1, 2);
    axesFrameIn = reshape(style.axes_frame_in, 1, 4);
    axesLeftIn = axesFrameIn(1);
    axesBottomIn = axesFrameIn(2);
    axesWidthIn = axesFrameIn(3);
    axesHeightIn = axesFrameIn(4);
    fig = figure('Visible', 'off', 'Color', 'w', 'Units', 'inches', ...
        'Position', [1 1 workingSizeIn], 'MenuBar', 'none', ...
        'ToolBar', 'none', 'NumberTitle', 'off', ...
        'Name', char("Raman - " + outputStem));
    closeFig = onCleanup(@() close(fig)); %#ok<NASGU>

    ax = axes('Parent', fig, 'Units', 'normalized');
    hold(ax, 'on');
    plot(ax, xy(:,1), xy(:,2), 'Color', lineRGB, ...
        'LineWidth', style.line_width_pt);

    ax.Position = [axesLeftIn / workingSizeIn(1), ...
                   axesBottomIn / workingSizeIn(2), ...
                   axesWidthIn / workingSizeIn(1), ...
                   axesHeightIn / workingSizeIn(2)];

    ax.XLim = options.XLim;
    if isempty(yLimits)
        ySpan = max(xy(:,2)) - min(xy(:,2));
        if ySpan <= 0
            ySpan = 1;
        end
        ax.YLim = [min(xy(:,2)) - 0.05 * ySpan, max(xy(:,2)) + 0.10 * ySpan];
    else
        ax.YLim = yLimits;
    end

    majorTicks = ax.XLim(1):style.x_major_tick:ax.XLim(2);
    minorTicks = ax.XLim(1):style.x_minor_tick:ax.XLim(2);
    minorTicks = setdiff(minorTicks, majorTicks);
    ax.XTick = majorTicks;
    ax.XAxis.TickDirection = style.tick_direction;
    tickLengthNorm = (style.major_tick_length_pt / 72.0) / axesWidthIn;
    ax.XAxis.TickLength = [tickLengthNorm tickLengthNorm];
    ax.XMinorTick = 'off';
    minorTickData = (style.minor_tick_length_pt / 72.0) / axesHeightIn * ...
                    (ax.YLim(2) - ax.YLim(1));
    for k = 1:numel(minorTicks)
        line(ax, [minorTicks(k) minorTicks(k)], ...
             [ax.YLim(1), ax.YLim(1) - minorTickData], ...
             'Color', 'k', 'LineWidth', style.axis_line_width_pt, ...
             'Clipping', 'off');
    end
    ax.XAxis.LineWidth = style.axis_line_width_pt;
    ax.YAxis.LineWidth = style.axis_line_width_pt;
    ax.LineWidth = style.axis_line_width_pt;

    ax.YAxis.TickValues = [];
    ax.YAxis.MinorTickValues = [];
    ax.YAxis.TickLabels = [];
    ax.YAxis.TickDirection = 'none';

    ax.FontName = style.font_name;
    ax.FontSize = style.font_size_pt;
    ax.XLabel = xlabel(ax, 'Raman Shift (cm^{-1})', ...
        'FontName', style.font_name, 'FontSize', style.font_size_pt, ...
        'Interpreter', 'tex');
    ax.YLabel = ylabel(ax, 'Intensity (a.u.)', ...
        'FontName', style.font_name, 'FontSize', style.font_size_pt, ...
        'Interpreter', 'tex');
    xLabelShiftData = style.x_label_extra_down_px / (axesHeightIn * style.dpi) * ...
                      (ax.YLim(2) - ax.YLim(1));
    yLabelShiftData = style.y_label_extra_left_px / (axesWidthIn * style.dpi) * ...
                      (ax.XLim(2) - ax.XLim(1));
    ax.XLabel.Position(2) = ax.XLabel.Position(2) - xLabelShiftData;
    ax.YLabel.Position(1) = ax.YLabel.Position(1) - yLabelShiftData;
    ax.Box = 'off';
    ax.XGrid = 'off';
    ax.YGrid = 'off';
    ax.Layer = 'top';
    ax.Color = 'w';
    line(ax, ax.XLim, [ax.YLim(2) ax.YLim(2)], ...
         'Color', 'k', 'LineWidth', style.axis_line_width_pt, 'Clipping', 'off');
    line(ax, [ax.XLim(2) ax.XLim(2)], ax.YLim, ...
         'Color', 'k', 'LineWidth', style.axis_line_width_pt, 'Clipping', 'off');

    lgd = legend(ax, char(outputStem), 'Location', 'northeast', ...
        'Orientation', 'horizontal', 'Box', style.legend_box, ...
        'FontName', style.font_name, 'FontSize', style.font_size_pt, ...
        'Interpreter', 'none');
    drawnow;
    [lgd, legendPadRightPx, legendOk, legendText, legendFontSize] = ...
        place_legend_with_fallback(fig, lgd, ax, style, workingSizeIn, sampleKey, outputStem);
    if ~legendOk
        error('ramanMatlab:LegendOverlap', 'No safe legend position was found.');
    end

    overlayAx = axes('Parent', fig, 'Units', 'normalized', ...
        'Position', [0 0 1 1], 'Visible', 'off', ...
        'HandleVisibility', 'off', 'Color', 'none');
    txt = text(overlayAx, 0, 0, ...
        sprintf('I_D/I_G=%s', fit.ratio_sig2), ...
        'Units', 'normalized', 'FontName', style.font_name, ...
        'FontSize', style.font_size_pt, 'Interpreter', 'tex', ...
        'HorizontalAlignment', 'center', 'VerticalAlignment', 'middle', ...
        'Margin', 0.001);

    idigYCandidates = reshape(style.idig_center_y_axes, 1, []);
    if isfield(style.sample_idig_y_axes, sampleKey)
        idigYCandidates = [style.sample_idig_y_axes.(sampleKey), idigYCandidates];
    end
    [~, overlapOk, overlapReport] = place_idig_clear( ...
        fig, txt, lgd, ax, style, idigYCandidates);
    if ~overlapOk
        error('ramanMatlab:Overlap', 'Visual overlap check failed for legend or I_D/I_G label: %s', jsonencode(overlapReport));
    end

    drawnow;
    tempDir = tempname;
    mkdir(tempDir);
    cleanupTemp = onCleanup(@() rmdir(tempDir, 's')); %#ok<NASGU>
    tempTif = fullfile(tempDir, outputStem + '.tif');
    tempFig = fullfile(tempDir, outputStem + '.fig');

    exportgraphics(fig, tempTif, 'ContentType', 'image', ...
        'Resolution', style.dpi, 'BackgroundColor', 'white', ...
        'Padding', style.export_padding, 'Units', 'inches');
    rgb = imread(tempTif);
    imwrite(rgb, tempTif, 'tif', 'Compression', 'lzw', ...
        'Resolution', style.dpi, 'WriteMode', 'overwrite');
    savefig(fig, tempFig);

    info = imfinfo(tempTif);
    if isfield(info, 'XResolution')
        dpiX = double(info.XResolution);
    else
        dpiX = NaN;
    end
    if isfield(info, 'YResolution')
        dpiY = double(info.YResolution);
    else
        dpiY = NaN;
    end
    if any(~isfinite([dpiX dpiY])) || abs(dpiX - style.dpi) > 0.5 || abs(dpiY - style.dpi) > 0.5
        error('ramanMatlab:BadDpi', 'Exported TIF resolution is not 300 dpi (x=%g, y=%g).', dpiX, dpiY);
    end

    [inkMarginsPx, tifSizePx] = measure_ink_margins(tempTif);
    expectedSizePx = round(workingSizeIn * style.dpi);
    if any(tifSizePx ~= expectedSizePx)
        error('ramanMatlab:BadCanvas', 'TIF size %s px does not match canvas %s px.', ...
            mat2str(tifSizePx), mat2str(expectedSizePx));
    end

    fig.PaperUnits = 'inches';
    fig.PaperPosition = [0 0 tifSizePx(1) / style.dpi tifSizePx(2) / style.dpi];
    fig.PaperSize = [tifSizePx(1) / style.dpi tifSizePx(2) / style.dpi];
    savefig(fig, tempFig);
    editFig = openfig(tempFig, 'invisible');
    editFig.Visible = 'on';
    savefig(editFig, tempFig);
    close(editFig);

    moved = {};
    try
        moved{end+1} = publish_noclobber(tempTif, tifPath, options.Force); %#ok<AGROW>
        moved{end+1} = publish_noclobber(tempFig, figPath, options.Force); %#ok<AGROW,NASGU>
    catch ME
        for k = 1:numel(moved)
            if isfile(moved{k})
                delete(moved{k});
            end
        end
        rethrow(ME);
    end

    result = struct();
    result.data_file = char(dataFile);
    result.output_stem = char(outputStem);
    result.fit_method = fit.method;
    result.ratio_raw = fit.ratio_raw;
    result.ratio_sig2 = fit.ratio_sig2;
    result.peak_validation = fit.peak_validation;
    result.scope_validation = fit.scope_validation;
    result.tif = char(tifPath);
    result.fig = char(figPath);
    result.dpi = [dpiX dpiY];
    result.tiff_compression = info.Compression;
    result.pixels = tifSizePx;
    result.ink_margins_px = inkMarginsPx;
    result.overlap_ok = overlapOk;
    result.legend_pad_right_px = legendPadRightPx;
    result.legend_text = legendText;
    result.legend_font_size = legendFontSize;
    result.overlap_report = overlapReport;
    result.style = style;
    fprintf('MATLAB_RESULT_JSON=%s\n', jsonencode(result));
end


function [lgd, chosenPadPx, ok, chosenText, chosenFontSize] = ...
        place_legend_with_fallback(fig, lgd, ax, style, workingSizeIn, sampleKey, stem)
    variants = legend_text_variants(char(stem));
    fontSizes = [style.font_size_pt, 20, 18, 16, 14];
    ok = false;
    chosenPadPx = style.legend_pad_right_in * style.dpi;
    chosenText = char(stem);
    chosenFontSize = style.font_size_pt;
    for fontIdx = 1:numel(fontSizes)
        for textIdx = 1:numel(variants)
            lgd.String = variants{textIdx};
            lgd.FontSize = fontSizes(fontIdx);
            drawnow;
            [lgd, chosenPadPx, ok] = place_legend_clear( ...
                fig, lgd, ax, style, workingSizeIn, sampleKey);
            if ok
                chosenText = variants{textIdx};
                chosenFontSize = fontSizes(fontIdx);
                return;
            end
        end
    end
end


function variants = legend_text_variants(stem)
    variants = {stem};
    separators = regexp(stem, '[_-]');
    if ~isempty(separators)
        [~, order] = sort(abs(separators - numel(stem) / 2.0));
        for k = 1:numel(order)
            cut = separators(order(k));
            variants{end+1} = sprintf('%s\n%s', stem(1:cut), stem(cut+1:end)); %#ok<AGROW>
        end
    elseif numel(stem) > 14
        cut = ceil(numel(stem) / 2.0);
        variants{end+1} = sprintf('%s\n%s', stem(1:cut), stem(cut+1:end)); %#ok<AGROW>
    end
end


function [lgd, chosenPadPx, ok] = place_legend_clear( ...
        fig, lgd, ax, style, workingSizeIn, sampleKey)
    defaultPadPx = style.legend_pad_right_in * style.dpi;
    samplePadPx = defaultPadPx;
    if isfield(style.sample_legend_pad_right_px, sampleKey)
        samplePadPx = style.sample_legend_pad_right_px.(sampleKey);
    end
    candidates = [samplePadPx, 25, 40, defaultPadPx, 80];
    legendWidth = lgd.Position(3);
    legendHeight = lgd.Position(4);
    axesRightNorm = (ax.Position(1) + ax.Position(3));
    axesTopNorm = (ax.Position(2) + ax.Position(4));
    padY = style.legend_pad_top_in / workingSizeIn(2);
    ok = false;
    chosenPadPx = candidates(end);
    for k = 1:numel(candidates)
        if k > 1 && any(candidates(k) == candidates(1:k-1))
            continue;
        end
        padX = candidates(k) / (workingSizeIn(1) * style.dpi);
        lgd.Position = [axesRightNorm - padX - legendWidth, ...
                        axesTopNorm - padY - legendHeight, ...
                        legendWidth, legendHeight];
        drawnow;
        [ok, ~] = check_overlap(fig, {lgd}, {'Legend'});
        chosenPadPx = candidates(k);
        if ok
            return;
        end
    end
end


function [txt, ok, report] = place_idig_clear(fig, txt, lgd, ax, style, yCandidates)
    ok = false;
    report = struct([]);
    for yIdx = 1:numel(yCandidates)
        axesX = style.idig_center_x_axes;
        axesY = yCandidates(yIdx);
        figX = ax.Position(1) + axesX * ax.Position(3);
        figY = ax.Position(2) + axesY * ax.Position(4);
        txt.Position = [figX, figY, 0];
        drawnow;
        [ok, report] = check_overlap(fig, {lgd, txt}, {'Legend', 'I_D/I_G'});
        if ok
            return;
        end
    end
end


function [ok, report] = check_overlap(fig, handles, names)
    if nargin < 3
        if numel(handles) == 2
            names = {'Legend', 'I_D/I_G'};
        else
            names = {'Legend'};
        end
    end
    ok = true;
    report = struct([]);
    savedVisible = cell(size(handles));
    boxes = cell(size(handles));
    for k = 1:numel(handles)
        savedVisible{k} = handles{k}.Visible;
        if isa(handles{k}, 'matlab.graphics.illustration.Legend')
            boxes{k} = handles{k}.Position;
        else
            boxes{k} = handles{k}.Extent;
        end
    end
    restoreVisibility = onCleanup(@() restore_handles(handles, savedVisible)); %#ok<NASGU>
    for k = 1:numel(handles)
        handles{k}.Visible = 'off';
    end
    drawnow;

    probeDir = tempname;
    mkdir(probeDir);
    cleanupProbe = onCleanup(@() rmdir(probeDir, 's')); %#ok<NASGU>
    probe = fullfile(probeDir, 'overlap_probe.png');
    exportgraphics(fig, probe, 'ContentType', 'image', 'Resolution', 150, ...
        'BackgroundColor', 'white', 'Padding', 'figure', 'Units', 'inches');
    rgb = imread(probe);
    gray = 0.2989 * double(rgb(:,:,1)) + ...
           0.5870 * double(rgb(:,:,2)) + ...
           0.1140 * double(rgb(:,:,3));
    [h, w] = size(gray);

    for k = 1:numel(handles)
        b = boxes{k};
        x0 = floor(b(1) * w) - 4;
        x1 = ceil((b(1) + b(3)) * w) + 4;
        y0 = floor((1 - (b(2) + b(4))) * h) - 4;
        y1 = ceil((1 - b(2)) * h) + 4;
        outside = x0 < 0 || y0 < 0 || x1 > w || y1 > h;
        x0 = max(1, x0);
        y0 = max(1, y0);
        x1 = min(w, x1);
        y1 = min(h, y1);
        darkPixels = 0;
        if x1 >= x0 && y1 >= y0
            darkPixels = sum(gray(y0:y1, x0:x1) < 240, 'all');
        end
        bad = outside || darkPixels >= 6;
        ok = ok && ~bad;
        if outside
            verdict = 'out of bounds';
        elseif bad
            verdict = 'overlaps curve/axes';
        else
            verdict = 'clear';
        end
        report(k).name = names{k};
        report(k).dark_pixels = double(darkPixels);
        report(k).verdict = verdict;
        report(k).bbox_normalized = b;
    end
end


function [marginsPx, sizePx] = measure_ink_margins(tifPath)
    rgb = imread(tifPath);
    gray = 0.2989 * double(rgb(:,:,1)) + ...
           0.5870 * double(rgb(:,:,2)) + ...
           0.1140 * double(rgb(:,:,3));
    mask = gray < 250;
    if ~any(mask(:))
        error('ramanMatlab:BlankImage', 'Exported TIF contains no visible ink.');
    end
    [ys, xs] = find(mask);
    [h, w] = size(gray);
    sizePx = [w h];
    marginsPx = [min(xs)-1, min(ys)-1, w-max(xs), h-max(ys)];
end


function restore_handles(handles, visible)
    for k = 1:numel(handles)
        handles{k}.Visible = visible{k};
    end
end


function published = publish_noclobber(source, destination, force)
    if force
        if isfile(destination)
            delete(destination);
        end
        movefile(source, destination, 'f');
        published = char(destination);
        return;
    end

    if isfile(destination)
        error('ramanMatlab:OutputExists', 'Refusing to overwrite: %s', destination);
    end

    if ispc
        % .NET File.Move fails when the destination exists, closing the race
        % between the preflight check and publication on Windows.
        System.IO.File.Move(char(source), char(destination));
    else
        movefile(source, destination);
    end
    published = char(destination);
end
