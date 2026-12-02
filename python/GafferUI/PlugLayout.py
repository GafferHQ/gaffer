##########################################################################
#
#  Copyright (c) 2014, Image Engine Design Inc. All rights reserved.
#  Copyright (c) 2014, John Haddon. All rights reserved.
#
#  Redistribution and use in source and binary forms, with or without
#  modification, are permitted provided that the following conditions are
#  met:
#
#      * Redistributions of source code must retain the above
#        copyright notice, this list of conditions and the following
#        disclaimer.
#
#      * Redistributions in binary form must reproduce the above
#        copyright notice, this list of conditions and the following
#        disclaimer in the documentation and/or other materials provided with
#        the distribution.
#
#      * Neither the name of John Haddon nor the names of
#        any other contributors to this software may be used to endorse or
#        promote products derived from this software without specific prior
#        written permission.
#
#  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS
#  IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
#  THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
#  PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR
#  CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
#  EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
#  PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
#  PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
#  LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING
#  NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
#  SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
##########################################################################

import re
import sys
import functools
import collections

import imath

import IECore

import Gaffer
import GafferUI

from PySide6 import QtWidgets

## A class for laying out widgets to represent all the plugs held on a particular parent.
#
# Per-plug metadata support :
#
#	- "<layoutName>:index" controls ordering of plugs within the layout
#	- "<layoutName>:section" places the plug in a named section of the layout
#	- "<layoutName>:divider" specifies whether or not a plug should be followed by a divider
#	- "<layoutName>:activator" the name of an activator to control editability,
#	  or a boolean value to control it directly
#	- "<layoutName>:visibilityActivator" the name of an activator to control visibility,
#	  or a boolean value to control it directly
#	- "<layoutName>:accessory" groups as an accessory to the previous widget
#	- "<layoutName>:width" gives a specific width to the plug's widget
#
# Per-parent metadata support :
#
#   - <layoutName>:section:sectionName:summary" dynamic metadata entry returning a
#     string to be used as a summary for the section.
#   - <layoutName>:section:sectionName:collapsed" boolean indicating whether or
#     not a section should be collapsed initially.
#   - "<layoutName>:activator:activatorName" a dynamic boolean metadata entry to control
#     the activation of plugs within the layout
#   - "<layoutName>:activators" a dynamic metadata entry returning a CompoundData of booleans
#     for several named activators.
#
# ## Custom widgets
#
# Custom widgets unassociated with any specific plugs may also be added to plug layouts.
# This can be useful when customising user interfaces for a particular facility - for instance
# to display asset management information for each node.
#
# A custom widget is specified using parent metadata entries starting with
# "<layoutName>:customWidget:Name:" prefixes, where "Name" is a unique identifier for the
# custom widget :
#
#   - "<layoutName>:customWidget:Name:widgetType" specifies a string containing the fully qualified
#     name of a python callable which will be used to create the widget. This callable will be passed
#     the same parent GraphComponent (node or plug) that the PlugLayout is being created for.
#   - "<layoutName>:customWidget:Name:*" as for the standard per-plug "<layoutName>:*" metadata, so custom
#     widgets may be assigned to a section, reordered, given activators etc.
#
class PlugLayout( GafferUI.Widget ) :

	def __init__( self, parent, orientation = GafferUI.ListContainer.Orientation.Vertical, layoutName = "layout", rootSection = "", embedded = False, **kw ) :

		assert( isinstance( parent, ( Gaffer.Node, Gaffer.Plug ) ) )

		# embedded indicates that the PlugLayout is embedded in another layout
		# which affects how the widget is built
		self.__embedded = embedded

		self.__layout = _TabLayout( orientation, embedded = embedded ) if isinstance( parent, Gaffer.Node ) and not rootSection else _CollapsibleLayout( orientation )

		GafferUI.Widget.__init__( self, self.__layout, **kw )

		self.__parent = parent
		self.__layoutName = layoutName
		# not to be confused with __rootSection, which holds an actual _Section object
		self.__rootSectionName = rootSection

		# we need to connect to the childAdded/childRemoved signals on
		# the parent so we can update the ui when plugs are added and removed.
		parent.childAddedSignal().connect( Gaffer.WeakMethod( self.__childAddedOrRemoved ) )
		parent.childRemovedSignal().connect( Gaffer.WeakMethod( self.__childAddedOrRemoved ) )

		# since our layout is driven by metadata, we must respond dynamically
		# to changes in that metadata.
		Gaffer.Metadata.plugValueChangedSignal( self.__node() ).connect( Gaffer.WeakMethod( self.__plugMetadataChanged ) )
		if isinstance( self.__parent, Gaffer.Node ) :
			Gaffer.Metadata.nodeValueChangedSignal( self.__parent ).connect(
				Gaffer.WeakMethod( self.__nodeMetadataChanged )
			)

		# and since our activations are driven by plug values, we must respond
		# when the plugs are dirtied.
		self.__node().plugDirtiedSignal().connect( Gaffer.WeakMethod( self.__plugDirtied ) )

		# frequently events that trigger a ui update come in batches, so we
		# perform the update lazily using a LazyMethod. the dirty variables
		# keep track of the work we'll need to do in the update.
		self.__layoutDirty = True
		self.__activationsDirty = True
		self.__summariesDirty = True

		# mapping from layout item to widget, where the key is either a plug or
		# the name of a custom widget (as returned by layoutOrder()).
		self.__widgets = {}
		self.__rootSection = _Section( self.__parent )

		# Set up an appropriate context in which to view the plugs.
		self.__contextTracker = GafferUI.ContextTracker.acquireForFocus( parent )
		self.__contextTracker.changedSignal( parent ).connect( Gaffer.WeakMethod( self.__contextChanged ) )

		self.__filterFunctions = {}

		self.__visibilityChangedConnection = None

		# Build the layout
		self.__update()

	def context( self ) :

		return self.__contextTracker.context( self.__parent )

	## Returns a PlugValueWidget representing the specified child plug.
	def plugValueWidget( self, childPlug ) :

		self.__updateLazily.flush( self )

		w = self.__widgets.get( childPlug, None )
		if w is None :
			return w
		elif isinstance( w, GafferUI.PlugValueWidget ) :
			return w
		else :
			return w.plugValueWidget()

	## Returns the custom widget registered with the specified name.
	def customWidget( self, name ) :

		self.__updateLazily.flush( self )

		return self.__widgets.get( name )

	## Returns the list of section names that will be used when laying
	# out the plugs of the specified parent. The sections are returned
	# in the order in which they will be created.
	@classmethod
	def layoutSections( cls, parent, includeCustomWidgets = False, layoutName = "layout" ) :

		d = collections.OrderedDict()
		for item in cls.layoutOrder( parent, includeCustomWidgets, layoutName = layoutName ) :
			sectionPath = cls.__staticSectionPath( item, parent, layoutName )
			sectionName = ".".join( sectionPath )
			d[sectionName] = 1

		return list( d.keys() )

	## Returns the child plugs of the parent in the order in which they
	# will be laid out, based on "<layoutName>:index" Metadata entries. If
	# includeCustomWidgets is True, then the positions of custom widgets
	# are represented by the appearance of the names of the widgets as
	# strings within the list. If a section name is specified, then the
	# result will be filtered to include only items in that section.
	@classmethod
	def layoutOrder( cls, parent, includeCustomWidgets = False, section = None, layoutName = "layout", rootSection = "" ) :

		items = parent.children( Gaffer.Plug )
		items = [ plug for plug in items if not plug.getName().startswith( "__" ) ]

		if includeCustomWidgets :
			for name in Gaffer.Metadata.registeredValues( parent ) :
				m = re.match( layoutName + ":customWidget:(.+):widgetType", name )
				if m and cls.__metadataValue( parent, name ) :
					items.append( m.group( 1 ) )

		itemsAndIndices = []
		for item in items :
			index = cls.__staticItemMetadataValue( item, "index", parent, layoutName )
			if index is not None :
				if index < 0 :
					index = len( items ) + index
			itemsAndIndices.append( ( item, index ) )

		availableIndices = iter( sorted( set( range( 0, len( items ) ) ) - { x[1] for x in itemsAndIndices } ) )
		itemsAndIndices = [
			( item, index if index is not None else next( availableIndices ) ) for item, index in itemsAndIndices
		]

		items = [ x[0] for x in sorted( itemsAndIndices, key = lambda x : x[1] ) ]

		if section is not None :
			sectionPath = section.split( "." ) if section else []
			items = [ item for item in items if cls.__staticSectionPath( item, parent, layoutName ) == sectionPath ]

		if rootSection :
			rootSectionPath = rootSection.split( "." if rootSection else [] )
			items = [ item for item in items if cls.__staticSectionPath( item, parent, layoutName )[:len(rootSectionPath)] == rootSectionPath ]

		return items

	# Adds a function identified by `name` to be used to determine plug visibility.
	# `filterFunction` is a function that accepts a `Gaffer.Plug` and returns `True`
	# if the Plug should be visible and `False` otherwise. A plug's visibility is
	# determined by the intersection of all plug filter functions. This filtering is
	# in addition to metadata-defined visibility activators.
	def setFilter( self, name, filterFunction ) :

		if self.getFilter( name ) == filterFunction :
			return
		self.__filterFunctions[name] = filterFunction
		self.__activationsDirty = True
		self.__updateLazily()


	# Returns the function used to determine plug visibility for a named filter.
	def getFilter( self, name ) :

		return self.__filterFunctions.get( name, None )

	# Removes a named filter function.
	def removeFilter( self, name ) :

		if name in self.__filterFunctions :
			del self.__filterFunctions[name]
			self.__activationsDirty = True
			self.__updateLazily()

	@GafferUI.LazyMethod()
	def __updateLazily( self ) :

		self.__update()

	def __update( self ) :

		activateLayouts = False

		if self.__layoutDirty :
			self.__updateLayout()
			self.__layoutDirty = False
			activateLayouts = True

		if self.__activationsDirty :
			if self.__updateActivations() :
				activateLayouts = True
			self.__activationsDirty = False

		if self.__summariesDirty :
			self.__updateSummariesWalk( self.__rootSection )
			self.__summariesDirty = False

		# delegate to our layout class to create a concrete
		# layout from the section definitions.

		self.__layout.update(
			self.__rootSection,
			# When filters are active, automatically reveal all visible plugs
			# if we've whittled it down to less than 6.
			revealChildren = len( self.__filterFunctions ) and len( [
				widget for item, widget in self.__widgets.items()
				if isinstance( item, Gaffer.Plug ) and widget is not None and widget.getVisible()
			] ) < 6,
		)

		if activateLayouts :
			if self.visible() :
				# Activate all layouts now. This works around flicker caused by widgets changing
				# size after an initial round of layout. One culprit seems to be the usage
				# of `QtWidgets.QLayout.SizeConstraint.SetMinAndMaxSize` by Widget - see comments there.
				self.__activateQtLayouts()
			else :
				# Defer activation until the PlugLayout is visible.
				if self.__visibilityChangedConnection is None :
					self.__visibilityChangedConnection = self.visibilityChangedSignal().connect(
						Gaffer.WeakMethod( self.__visibilityChanged ), scoped = True
					)

	def __updateLayout( self ) :

		# get the items to lay out - these are a combination
		# of plugs and strings representing custom widgets.
		items = self.layoutOrder( self.__parent, includeCustomWidgets = True, layoutName = self.__layoutName, rootSection = self.__rootSectionName )

		# ditch widgets we don't need any more

		itemsSet = set( items )
		self.__widgets = { k : v for k, v in self.__widgets.items() if k in itemsSet }

		# ditch widgets whose metadata type has changed - we must recreate these.
		self.__widgets = {
			k : v for k, v in self.__widgets.items()
			if isinstance( k, str ) or v is not None and Gaffer.Metadata.value( k, "plugValueWidget:type" ) == v.__plugValueWidgetType
		}


		# make (or reuse existing) widgets for each item, and sort them into
		# sections.
		rootSectionDepth = self.__rootSectionName.count( "." ) + 1 if self.__rootSectionName else 0
		self.__rootSection.clear()

		# Unparent existing accessory widgets from their previous _AccessoryRow.
		# Accessories will be parented to their new row below, non-accessories
		# must be unparented so Qt does not delete them along with the old row.
		for widget in self.__widgets.values() :
			if widget is not None and isinstance( widget.parent(), _AccessoryRow ) :
				widget.parent().removeChild( widget )

		for item in items :

			if item not in self.__widgets :
				if isinstance( item, Gaffer.Plug ) :
					widget = self.__createPlugWidget( item )
				else :
					widget = self.__createCustomWidget( item )
				self.__widgets[item] = widget
			else :
				widget = self.__widgets[item]
				self.__setWidthFromMetadata(
					widget.plugValueWidget() if isinstance( widget, GafferUI.PlugWidget ) else widget,
					item
				)

			if widget is None :
				continue

			section = self.__rootSection
			for sectionName in self.__sectionPath( item )[rootSectionDepth:] :
				section = section.subsection( sectionName )

			if len( section.widgets ) and self.__itemMetadataValue( item, "accessory" ) :
				if isinstance( section.widgets[-1], _AccessoryRow ) :
					section.widgets[-1].append( widget )
				else :
					row = _AccessoryRow()
					row.append( section.widgets[-1] )
					row.append( widget )
					section.widgets[-1] = row
			else :
				section.widgets.append( widget )

			if self.__itemMetadataValue( item, "divider" ) :
				section.widgets.append( GafferUI.Divider(
					GafferUI.Divider.Orientation.Horizontal if self.__layout.orientation() == GafferUI.ListContainer.Orientation.Vertical else GafferUI.Divider.Orientation.Vertical
				) )

	def __updateActivations( self ) :

		with self.context() :
			# Must scope the context when getting activators, because they are typically
			# computed from the plug values, and may therefore trigger a compute.
			activators = self.__metadataValue( self.__parent, self.__layoutName + ":activators" ) or {}

		activators = { k : v.value for k, v in activators.items() } # convert CompoundData of BoolData to dict of booleans

		def active( activatorMetadata ) :

			if activatorMetadata is None or activatorMetadata == "" :
				return True
			elif isinstance( activatorMetadata, bool ) :
				return activatorMetadata
			else :
				assert( isinstance( activatorMetadata, str ) )
				activatorName = activatorMetadata
				result = activators.get( activatorName )
				if result is None :
					metadataName = self.__layoutName + ":activator:" + activatorName
					result = self.__metadataValue( self.__parent, metadataName )
					if isinstance( result, str ) :
						localsAndGlobals = { "parent" : self.__parent }
						result = eval( result, localsAndGlobals, localsAndGlobals )
					if result is None and metadataName not in Gaffer.Metadata.registeredValues( self.__parent ) :
						IECore.msg(
							IECore.Msg.Level.Warning, "PlugLayout",
							"Activator metadata `{}` not registered".format( metadataName )
						)
					result = result if result is not None else False
					activators[activatorName] = result

				return result

		visibilityChanged = False
		for item, widget in self.__widgets.items() :
			if widget is not None :
				with self.context() :
					widget.setEnabled( active( self.__itemMetadataValue( item, "activator" ) ) )
					visibleByFilters = all( f( item ) for f in self.__filterFunctions.values() if isinstance( item, Gaffer.Plug ) )
					visible = visibleByFilters and active( self.__itemMetadataValue( item, "visibilityActivator" ) )
				if visible != widget.getVisible() :
					widget.setVisible( visible )
					visibilityChanged = True

		return visibilityChanged

	def __updateSummariesWalk( self, section ) :

		with self.context() :
			# Must scope the context because summaries are typically
			# generated from plug values, and may therefore trigger
			# a compute.
			try :
				section.summary = self.__metadataValue( self.__parent, self.__layoutName + ":section:" + section.fullName + ":summary" ) or ""
			except Gaffer.ProcessException :
				section.summary = "<img src={}>".format( Gaffer.rootPath() / "graphics" / "errorSmall.png" )

		section.valuesChanged = False

		for subsection in section.subsections.values() :
			self.__updateSummariesWalk( subsection )
			# If one of our subsections has changed, we don't need to
			# check any of our own plugs, we just propagate the flag.
			if subsection.valuesChanged :
				section.valuesChanged = True

		if not section.valuesChanged :
			# Check our own widgets, this is a little icky, the alternative
			# would be to iterate our items, reverse engineer the section
			# then update that, but this allows us to early-out much sooner.
			for widget in section.widgets :
				if self.__widgetPlugValuesChanged( widget ) :
					section.valuesChanged = True
					break

	def __visibilityChanged( self, widget ) :

		# We were invisible when we made the connection,
		# but Qt also sends hide events to widgets which have never been shown.
		# Stay connected until we're really visible.
		if not self.visible() :
			return

		self.__activateQtLayouts()
		# Disable signal handling until we need it again, at which
		# point we'll reconnect.
		self.__visibilityChangedConnection = None

	def __activateQtLayouts( self ) :

		self.__qtLayoutActivationRequested = False

		# Bottom-up activation of the layout of this widget and
		# its descendants. This works around flicker when widgets
		# using the SetMinAndMaxSize constraint are shown.
		qtWidget = self._qtWidget()
		for widget in reversed( [ qtWidget ] + qtWidget.findChildren( QtWidgets.QWidget ) ) :
			layout = widget.layout()
			if layout is not None :
				layout.activate()

		# Also activate the ancestors. If our size has changed,
		# the deferred layout of an ancestor would also flicker.
		ancestor = qtWidget.parentWidget()
		while ancestor is not None :
			layout = ancestor.layout()
			if layout is not None :
				layout.activate()
			if ancestor.isWindow() :
				break
			ancestor = ancestor.parentWidget()

	@staticmethod
	def __widgetPlugValuesChanged( widget ) :

		plugs = []
		if isinstance( widget, GafferUI.PlugWidget ) :
			widget = widget.plugValueWidget()
		if hasattr( widget, 'getPlugs' ) :
			plugs = widget.getPlugs()

		return any( GafferUI.LabelPlugValueWidget._hasUserValue( p ) for p in plugs )

	def __import( self, path ) :

		path = path.split( "." )
		result = __import__( path[0] )
		for n in path[1:] :
			result = getattr( result, n )

		return result

	def __setWidthFromMetadata( self, widget, item ) :

		width = self.__itemMetadataValue( item, "width" )
		if width is not None :
			widget._qtWidget().setFixedWidth( width )

		minimumWidth = self.__itemMetadataValue( item, "minimumWidth" )
		if minimumWidth is not None :
			widget._qtWidget().setMinimumWidth( minimumWidth )

		if widget._qtWidget().layout() is not None and ( width is not None or minimumWidth is not None ) :
			widget._qtWidget().layout().setSizeConstraint( QtWidgets.QLayout.SizeConstraint.SetDefaultConstraint )

	def __createPlugWidget( self, plug ) :

		result = GafferUI.PlugValueWidget.create( plug )
		if result is None :
			return result

		self.__setWidthFromMetadata( result, plug )

		if isinstance( result, GafferUI.PlugValueWidget ) and not result.hasLabel() and self.__itemMetadataValue( plug, "label" ) != "" :
			result = GafferUI.PlugWidget( result )
			if self.__layout.orientation() == GafferUI.ListContainer.Orientation.Horizontal :
				# undo the annoying fixed size the PlugWidget has applied
				# to the label.
				## \todo Shift all the label size fixing out of PlugWidget and just fix the
				# widget here if we're in a vertical orientation.
				result.labelPlugValueWidget().label()._qtWidget().setSizePolicy( QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed )
				result.labelPlugValueWidget()._qtWidget().layout().setSizeConstraint( QtWidgets.QLayout.SizeConstraint.SetMinAndMaxSize )

		# Store the metadata value that controlled the type created, so we can compare to it
		# in the future to determine if we can reuse the widget.
		result.__plugValueWidgetType = Gaffer.Metadata.value( plug, "plugValueWidget:type" )

		return result

	def __createCustomWidget( self, name ) :

		widgetType = self.__itemMetadataValue( name, "widgetType" )
		try :
			widgetClass = self.__import( widgetType )
			result = widgetClass( self.__parent )
			self.__setWidthFromMetadata( result, name )
		except Exception as e :
			message = "Could not create custom widget \"{}\" : {}".format( name, str( e ) )
			IECore.msg( IECore.Msg.Level.Error, "GafferUI.PlugLayout", message )

			result = _MissingCustomWidget( self.__parent, message )

		return result

	def __node( self ) :

		return self.__parent if isinstance( self.__parent, Gaffer.Node ) else self.__parent.node()

	@classmethod
	def __metadataValue( cls, plugOrNode, name ) :

		return Gaffer.Metadata.value( plugOrNode, name )

	@classmethod
	def __staticItemMetadataValue( cls, item, name, parent, layoutName ) :

		if isinstance( item, Gaffer.Plug ) :
			v = Gaffer.Metadata.value( item, layoutName + ":" + name )
			if v is None and name in ( "divider", "label" ) :
				# Backwards compatibility with old unprefixed metadata names.
				v = Gaffer.Metadata.value( item, name )
			return v
		else :
			return cls.__metadataValue( parent, layoutName + ":customWidget:" + item + ":" + name )

	def __itemMetadataValue( self, item, name ) :

		return self.__staticItemMetadataValue( item, name, parent = self.__parent, layoutName = self.__layoutName )

	@classmethod
	def __staticSectionPath( cls, item, parent, layoutName ) :

		m = None
		if isinstance( parent, Gaffer.Node ) :
			# Backwards compatibility with old metadata entry
			## \todo Remove
			m = cls.__staticItemMetadataValue( item, "nodeUI:section", parent, layoutName )
			if m == "header" :
				m = ""

		if m is None :
			m = cls.__staticItemMetadataValue( item, "section", parent, layoutName )

		return m.split( "." ) if m else []

	def __sectionPath( self, item ) :

		return self.__staticSectionPath( item, parent = self.__parent, layoutName = self.__layoutName )

	def __childAddedOrRemoved( self, *unusedArgs ) :

		# typically many children are added and removed at once, so
		# we do a lazy update so we can batch up several changes into one.
		# upheaval is over.
		self.__layoutDirty = True
		self.__activationsDirty = True
		self.__updateLazily()

	def __plugMetadataChanged( self, plug, key, reason ) :

		if plug.parent() == self.__parent :
			if key in (
				"divider",
				self.__layoutName + ":divider",
				self.__layoutName + ":index",
				self.__layoutName + ":section",
				self.__layoutName + ":accessory",
				self.__layoutName + ":width",
				"plugValueWidget:type"
			) :
				# We often see sequences of several metadata changes, so
				# we schedule a lazy update to batch them into one UI update.
				self.__layoutDirty = True
				self.__updateLazily()
		elif plug == self.__parent :
			self.__parentMetadataChanged( key )

	def __nodeMetadataChanged( self, node, key, reason ) :

		assert( node == self.__parent )
		self.__parentMetadataChanged( key )

	def __parentMetadataChanged( self, key ) :

		if re.match( self.__layoutName + ":section:.*:summary", key ) :
			self.__summariesDirty = True
			self.__updateLazily()
		elif re.match( self.__layoutName + ":customWidget:.*:(activator|visibilityActivator)", key ) :
			self.__activationsDirty = True
			self.__updateLazily()
		elif re.match( self.__layoutName + ":customWidget:.*", key ) :
			self.__layoutDirty = True
			self.__updateLazily()

	def __plugDirtied( self, plug ) :

		if plug.direction() != plug.Direction.In :
			return

		# Private plugs do not affect activations or summaries.
		relativeName = plug.relativeName( self.__node() )
		if relativeName.startswith( "__" ) or ".__" in relativeName :
			return

		# Activations can depend on any plug on this node.
		self.__activationsDirty = True

		# But summaries and `section.valuesChanged` can only depend
		# on plugs we are actually displaying.
		if self.__parent.isAncestorOf( plug ) :
			self.__summariesDirty = True

		self.__updateLazily()

	def __contextChanged( self, contextTracker ) :

		self.__activationsDirty = True
		self.__summariesDirty = True
		self.__updateLazily()

# A widget for filtering child plugs of a layout by the label of the plug.
#
# Per-widget metadata support :
#	<layoutName> corresponds to `PlugLayout.__layoutName` for the ancestor `PlugLayout`.
#	Common layout names include `layout` and `toolbarLayout`.
#	- "<layoutName>:filterEnabled" controls whether or not the filter will be applied
#	- "<layoutName>:filter" controls the string used for filtering plugs
class StandardFilterWidget( GafferUI.Widget ) :

	def __init__( self, parent, **kw ) :

		self.__listContainer = GafferUI.ListContainer( GafferUI.ListContainer.Orientation.Horizontal )

		GafferUI.Widget.__init__( self, self.__listContainer, **kw )

		self.__parentComponent = parent

		self.__filterEnabled = False

		with self.__listContainer :

			self.__filterButton = GafferUI.Button( "", "search.png", hasFrame = False )
			if "toolTip" in kw :
				self.__filterButton.setToolTip( kw["toolTip"] )
			self.__filterButton.clickedSignal().connect( Gaffer.WeakMethod( self.__filterButtonClicked ) )

			GafferUI.Spacer( size = imath.V2i( 4, 18 ), maximumSize = imath.V2i( 4, 18 ) )

			self.__filterText = GafferUI.TextWidget( "", placeholderText = "Filter..." )
			self.__filterText.textChangedSignal().connect( Gaffer.WeakMethod( self.__filterTextChanged ) )
			self.__filterText.editingFinishedSignal().connect( Gaffer.WeakMethod( self.__filterEditingFinished ) )

		self.parentChangedSignal().connect( Gaffer.WeakMethod( self.__parentChanged ) )

		self.__filterEnabled = Gaffer.Metadata.value( self.__parentComponent, "standardFilterWidget:filterEnabled" ) or False
		self.__filterText.setText( Gaffer.Metadata.value( self.__parentComponent, "standardFilterWidget:filter" ) or "" )

	def __parentChanged( self, widget ) :

		if self.__plugLayout() is None :
			p = widget.parent()
			while p.parent() is not None :
				p = p.parent()
			p.parentChangedSignal().connect( Gaffer.WeakMethod( self.__parentChanged ) )

		self.__updateWidgets()
		self.__updateFilter()

	def __plugFilter( self, filter, plug ) :

		label = Gaffer.Metadata.value( plug, "label" ).lower()
		return IECore.StringAlgo.matchMultiple( label, filter )

	def __plugLayout( self ) :

		return self.ancestor( GafferUI.PlugLayout )

	def __updateFilter( self ) :

		if self.__plugLayout() is None :
			return

		if self.__filterEnabled :
			filterValue = self.__filterText.getText().lower()
			filterValue = filterValue if IECore.StringAlgo.hasWildcards( filterValue ) else ( "*" + filterValue + "*" )
			self.__plugLayout().setFilter( "standard", functools.partial( Gaffer.WeakMethod( self.__plugFilter ), filterValue ) )
		else :
			self.__plugLayout().removeFilter( "standard" )

	def __filterButtonClicked( self, button ) :

		self.__filterEnabled = not self.__filterEnabled
		Gaffer.Metadata.registerValue( self.__parentComponent, "standardFilterWidget:filterEnabled", self.__filterEnabled, persistent = False )

		if self.__filterEnabled :
			self.__filterText.setSelection( 0, None )  # All
			self.__filterText.grabFocus()

		self.__updateFilter()
		self.__updateWidgets()

	def __filterTextChanged( self, textWidget ) :

		self.__updateFilter()

	def __filterEditingFinished( self, textWidget ) :

		Gaffer.Metadata.registerValue( self.__parentComponent, "standardFilterWidget:filter", textWidget.getText(), persistent = False )

	def __updateWidgets( self ) :

		self.__filterButton.setImage( "searchOn.png" if self.__filterEnabled else "search.png" )
		self.__filterText.setVisible( self.__filterEnabled )


PlugLayout.StandardFilterWidget = StandardFilterWidget

class _AccessoryRow( GafferUI.ListContainer ) :

	def __init__( self, **kw ) :

		GafferUI.ListContainer.__init__( self, GafferUI.ListContainer.Orientation.Horizontal, spacing = 4, **kw )

# The _Section class provides a simple abstract representation of a hierarchical
# layout. Each section contains a list of widgets to be displayed in that section,
# and an OrderedDict of named subsections.
class _Section( object ) :

	def __init__( self, _parent, _fullName = "" ) :

		self.__parent = _parent
		self.fullName = _fullName

		self.clear()

	def subsection( self, name ) :

		result = self.subsections.get( name )
		if result is not None :
			return result

		result = _Section(
			self.__parent,
			self.fullName + "." + name if self.fullName else name
		)

		self.subsections[name] = result
		return result

	def clear( self ) :

		self.widgets = []
		self.subsections = collections.OrderedDict()
		self.summary = ""
		self.valuesChanged = False

	def saveState( self, name, value ) :

		Gaffer.Metadata.registerValue( self.__parent, self.__stateName( name ), value, persistent = False )

	def restoreState( self, name ) :

		return Gaffer.Metadata.value( self.__parent, self.__stateName( name ) )

	def __stateName( self, name ) :

		return "layout:section:" + self.fullName + ":" + name

# The PlugLayout class deals with all the details of plugs, metadata and
# signals to define an abstract layout in terms of _Sections. It then
# delegates to the _Layout classes to create an actual layout in terms
# of Widgets. This allows us to present different layouts based on whether
# or the parent is a node (tabbed layout) or a plug (collapsible layout).
class _Layout( GafferUI.Widget ) :

	def __init__( self, topLevelWidget, orientation, **kw ) :

		GafferUI.Widget.__init__( self, topLevelWidget, **kw )

		self.__orientation = orientation

	def orientation( self ) :

		return self.__orientation

	# Returns `True` if the layout contains any visible widgets,
	# `False` otherwise.
	def update( self, section, revealChildren ) :

		raise NotImplementedError

class _TabLayout( _Layout ) :

	def __init__( self, orientation, embedded = False, **kw ) :

		self.__embedded = embedded

		self.__mainColumn = GafferUI.ListContainer( GafferUI.ListContainer.Orientation.Vertical )

		_Layout.__init__( self, self.__mainColumn, orientation, **kw )

		with self.__mainColumn :
			self.__widgetsColumn = GafferUI.ListContainer( self.orientation(), spacing = 4, borderWidth = 4 )
			self.__tabbedContainer = GafferUI.TabbedContainer()
			# if the TabLayout is embedded, we want to restrict the maximum width/height depending on the orientation
			if self.__embedded :
				if self.orientation() == GafferUI.ListContainer.Orientation.Vertical :
					self.__tabbedContainer._qtWidget().setSizePolicy( QtWidgets.QSizePolicy( QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Maximum ) )
				else :
					self.__tabbedContainer._qtWidget().setSizePolicy( QtWidgets.QSizePolicy( QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Expanding ) )

		self.__currentTabChangedConnection = self.__tabbedContainer.currentChangedSignal().connect(
			Gaffer.WeakMethod( self.__currentTabChanged )
		)

	# Note : We don't need to do anything for `revealChildren` because we can't
	# show more than one tab, and we hide empty tabs anyway. When searching, the
	# user wants to search the current tab first and only switch tabs if it becomes
	# empty, which is what will happen naturally.
	def update( self, section, revealChildren ) :

		self.__section = section
		self.__widgetsColumn[:] = section.widgets

		existingTabs = collections.OrderedDict()
		for tab in self.__tabbedContainer[:] :
			existingTabs[self.__tabbedContainer.getLabel( tab )] = tab

		updatedTabs = collections.OrderedDict()
		updatedTabVisibilities = []
		for name, subsection in section.subsections.items() :
			tab = existingTabs.get( name )
			if tab is None :
				# Use scroll bars only when the TabLayout is not embedded
				if self.__embedded :
					tab = GafferUI.Frame( borderWidth = 0, borderStyle = GafferUI.Frame.BorderStyle.None_ )
				else :
					tab = GafferUI.ScrolledContainer( borderWidth = 8 )
					if self.orientation() == GafferUI.ListContainer.Orientation.Vertical :
						tab.setHorizontalMode( GafferUI.ScrollMode.Never )
					else :
						tab.setVerticalMode( GafferUI.ScrollMode.Never )

				tab.setChild( _CollapsibleLayout( self.orientation() ) )
			updatedTabVisibilities.append( tab.getChild().update( subsection, revealChildren ) )
			updatedTabs[name] = tab

		if existingTabs.keys() != updatedTabs.keys() :
			with Gaffer.Signals.BlockedConnection( self.__currentTabChangedConnection ) :
				del self.__tabbedContainer[:]
				for name, tab in updatedTabs.items() :
					self.__tabbedContainer.append( tab, label = name )

		for index, subsection in enumerate( section.subsections.values() ) :
			self.__tabbedContainer.setTabVisible( self.__tabbedContainer[index], updatedTabVisibilities[index] )
			## \todo Consider how/if we should add a public tooltip API to TabbedContainer.
			self.__tabbedContainer._qtWidget().setTabToolTip( index, subsection.summary )

		if not len( existingTabs ) :
			currentTabIndex = self.__section.restoreState( "currentTab" ) or 0
			if currentTabIndex < len( self.__tabbedContainer ) :
				self.__tabbedContainer.setCurrent( self.__tabbedContainer[currentTabIndex] )

		haveVisibleWidgets = any( w.getVisible() for w in self.__widgetsColumn )
		haveVisibleTabs = any( self.__tabbedContainer.getTabVisible( t ) for t in self.__tabbedContainer )

		self.__widgetsColumn.setVisible( haveVisibleWidgets )
		self.__tabbedContainer.setVisible( haveVisibleTabs )

		return haveVisibleWidgets or haveVisibleTabs

	def __currentTabChanged( self, tabbedContainer, currentTab ) :

		self.__section.saveState( "currentTab", tabbedContainer.index( currentTab ) )

class _CollapsibleLayout( _Layout ) :

	def __init__( self, orientation, **kw ) :

		self.__column = GafferUI.ListContainer( orientation, spacing = 4 )

		_Layout.__init__( self, self.__column, orientation, **kw )

		self.__collapsibles = {} # Indexed by section name
		self.__collapsibleStateChangedSignals = {}

	def update( self, section, revealChildren ) :

		widgets = list( section.widgets )

		for name, subsection in section.subsections.items() :

			collapsible = self.__collapsibles.get( name )
			if collapsible is None :

				collapsible = GafferUI.Collapsible( name, _CollapsibleLayout( self.orientation() ), collapsed = True )
				# Hack to add margins at the top and bottom but not at the sides.
				## \todo This is exposed in the public API via the borderWidth
				# parameter to the Collapsible. That parameter sucks because a) it
				# makes a margin rather than a border, and b) it doesn't allow per-edge
				# control. Either make that make sense, or remove it and find a way
				# of deferring all this to the style.
				collapsible._qtWidget().layout().setContentsMargins( 0, 2, 0, 2 )

				collapsible.setCornerWidget( GafferUI.Label(), True )
				## \todo This is fighting the default sizing applied in the Label constructor. Really we need a standard
				# way of controlling size behaviours for all widgets in the public API.
				collapsible.getCornerWidget()._qtWidget().setSizePolicy( QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed )

				self.__collapsibleStateChangedSignals[name] = collapsible.stateChangedSignal().connect(
					functools.partial( Gaffer.WeakMethod( self.__collapsibleStateChanged ), subsection = subsection ),
					scoped = True
				)

				self.__collapsibles[name] = collapsible

			with Gaffer.Signals.BlockedConnection( self.__collapsibleStateChangedSignals[name] ) :
				collapsible.setCollapsed( not revealChildren and not subsection.restoreState( "collapsed" ) is False )

			collapsible.setVisible(
				collapsible.getChild().update( subsection, revealChildren )
			)

			collapsible.getCornerWidget().setText(
				"<small>" + "&nbsp;( " + subsection.summary + " )</small>" if subsection.summary else ""
			)

			currentValueChanged = collapsible._qtWidget().property( "gafferValueChanged" )
			if subsection.valuesChanged != currentValueChanged :
				collapsible._qtWidget().setProperty( "gafferValueChanged", subsection.valuesChanged )
				collapsible._repolish()

			widgets.append( collapsible )

		self.__column[:] = widgets

		return any( w.getVisible() for w in self.__column )

	def __collapsibleStateChanged( self, collapsible, subsection ) :

		subsection.saveState( "collapsed", collapsible.getCollapsed() )

class _MissingCustomWidget( GafferUI.Widget ) :

	def __init__( self, parent, warning, **kw ) :

		self.__image = GafferUI.Image( "warningSmall.png" )
		self.__warning = warning

		GafferUI.Widget.__init__( self, self.__image, **kw )

	def getToolTip( self ) :

		return self.__warning
