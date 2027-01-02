function (event) {
    // The plugin describes its ports for the loaded model, as JSON: docs/port-descriptions.md in TreeFallSound/pi-stomp
    var data = event.data

    function show(i) {
        var spec = data.ports['control_' + (i + 1)], value = data.values[i], text = ''
        var control = event.icon.find('[data-control=' + i + ']')
        // The same control in the gear menu, which mod-ui builds from the port's own name and 0-1 range.
        var port = '[mod-port-symbol=control_' + (i + 1) + ']'
        var row = event.settings.find('[mod-role=input-control-port]' + port).closest('.mod-knob')
        control.toggleClass('unused', !spec)
        row.toggle(!!spec)
        if (!spec) return
        if (spec.positions) {
            text = spec.positions[Math.round(value * (spec.positions.length - 1))]
        } else {
            text = (spec.min + (spec.max - spec.min) * value).toFixed(1)
        }
        control.find('.nam-model-name').text(spec.name).attr('title', spec.name)
        control.find('.nam-model-value').text(text)
        row.find('.mod-knob-title').text(spec.name).attr('title', spec.name)
        row.find('[mod-role=input-control-minimum]').text(spec.positions ? '' : spec.min)
        row.find('[mod-role=input-control-maximum]').text(spec.positions ? '' : spec.max)
        // Typing here would set the 0-1 port value, not the number shown.
        row.find('[mod-role=input-control-value]').text(text).attr('contenteditable', false)
    }

    function set(item) {
        if (item.uri && /#portDescriptions$/.test(item.uri)) {
            try { data.ports = JSON.parse(item.value) } catch (e) { return }
            var resizable = data.ports.quality_scale !== null
            event.icon.find('.nam-row-end').toggleClass('unused', !resizable)
            event.settings.find('[mod-role=input-control-port][mod-port-symbol=quality_scale]').closest('.mod-enumerated').toggle(resizable)
            event.icon.find('.mod-enumerated').toggleClass('short', resizable)
            for (var i = 0; i < 8; i++) show(i)
        } else if (item.symbol && item.symbol.indexOf('control_') === 0) {
            var index = parseInt(item.symbol.substr(8)) - 1
            data.values[index] = item.value
            show(index)
        }
    }

    if (event.type === 'start') {
        // The JSON itself is not for players.
        event.settings.find('[mod-role=input-parameter][mod-parameter-uri$="#portDescriptions"]').closest('.mod-string').hide()
        data.ports = {}
        data.values = [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]
        for (var i = 0; i < 8; i++) show(i)
        event.ports.forEach(set)
        event.parameters.forEach(set)
    } else if (event.type === 'change') {
        set(event)
    }
}
